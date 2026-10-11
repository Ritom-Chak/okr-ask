"""Model backends behind one interface.

The agent speaks a small neutral transcript format; each backend converts it to
its provider's wire format. Two backends:

- AnthropicBackend: Claude through the Anthropic SDK.
- OpenAICompatBackend: anything that serves /chat/completions with tool calling
  (Mistral, Groq, OpenRouter, Gemini's OpenAI endpoint, Ollama, vLLM ...).

Neutral messages
  {'role': 'user', 'text': str}
  {'role': 'assistant', 'text': str, 'tool_calls': [ToolCallReq, ...]}
  {'role': 'tool', 'results': [{'id', 'name', 'content', 'is_error'}, ...]}
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any, Protocol

import httpx

from .config import Settings


@dataclass
class ToolCallReq:
    id: str
    name: str
    input: dict
    extra: dict | None = None  # provider extras that must be echoed back (Gemini thought signatures)


@dataclass
class LLMResponse:
    text: str
    tool_calls: list[ToolCallReq] = field(default_factory=list)
    stop_reason: str = 'end'  # 'tool_use' when tool_calls is not empty
    input_tokens: int = 0
    output_tokens: int = 0


class Backend(Protocol):
    def complete(
        self, system: str, messages: list[dict], tools: list[dict], max_tokens: int
    ) -> LLMResponse: ...


# ---------------------------------------------------------------------------
# Anthropic
# ---------------------------------------------------------------------------


class AnthropicBackend:
    def __init__(self, model: str, api_key: str | None = None, client: Any = None) -> None:
        self.model = model
        if client is None:
            import anthropic

            client = anthropic.Anthropic(api_key=api_key)
        self.client = client

    @staticmethod
    def _convert(messages: list[dict]) -> list[dict]:
        out: list[dict] = []
        for m in messages:
            if m['role'] == 'user':
                out.append({'role': 'user', 'content': m['text']})
            elif m['role'] == 'assistant':
                blocks: list[dict] = []
                if m.get('text'):
                    blocks.append({'type': 'text', 'text': m['text']})
                for c in m.get('tool_calls', []):
                    blocks.append({'type': 'tool_use', 'id': c.id, 'name': c.name, 'input': c.input})
                out.append({'role': 'assistant', 'content': blocks})
            else:
                out.append(
                    {
                        'role': 'user',
                        'content': [
                            {
                                'type': 'tool_result',
                                'tool_use_id': r['id'],
                                'content': r['content'],
                                **({'is_error': True} if r.get('is_error') else {}),
                            }
                            for r in m['results']
                        ],
                    }
                )
        return out

    def complete(self, system, messages, tools, max_tokens) -> LLMResponse:
        resp = self.client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            system=system,
            tools=tools,
            messages=self._convert(messages),
        )
        text = ''.join(b.text for b in resp.content if b.type == 'text').strip()
        calls = [
            ToolCallReq(b.id, b.name, dict(b.input)) for b in resp.content if b.type == 'tool_use'
        ]
        return LLMResponse(
            text=text,
            tool_calls=calls,
            stop_reason='tool_use' if resp.stop_reason == 'tool_use' and calls else 'end',
            input_tokens=resp.usage.input_tokens,
            output_tokens=resp.usage.output_tokens,
        )


# ---------------------------------------------------------------------------
# OpenAI-compatible chat completions
# ---------------------------------------------------------------------------


class OpenAICompatBackend:
    def __init__(
        self,
        model: str,
        base_url: str,
        api_key: str | None = None,
        transport: httpx.BaseTransport | None = None,
        retries: int = 3,
        timeout: float = 120.0,
    ) -> None:
        self.model, self.retries = model, retries
        headers = {'content-type': 'application/json'}
        if api_key:
            headers['authorization'] = f'Bearer {api_key}'
        self.http = httpx.Client(
            base_url=base_url.rstrip('/'), headers=headers, timeout=timeout, transport=transport
        )

    @staticmethod
    def _tools(tools: list[dict]) -> list[dict]:
        out = []
        for t in tools:
            params = dict(t['input_schema'])
            if not params.get('required'):
                params.pop('required', None)  # some providers reject an empty list
            out.append(
                {
                    'type': 'function',
                    'function': {
                        'name': t['name'],
                        'description': t['description'],
                        'parameters': params,
                    },
                }
            )
        return out

    @staticmethod
    def _convert(system: str, messages: list[dict]) -> list[dict]:
        out: list[dict] = [{'role': 'system', 'content': system}]
        for m in messages:
            if m['role'] == 'user':
                out.append({'role': 'user', 'content': m['text']})
            elif m['role'] == 'assistant':
                msg: dict[str, Any] = {'role': 'assistant', 'content': m.get('text') or None}
                if m.get('tool_calls'):
                    msg['tool_calls'] = [
                        {
                            'id': c.id,
                            'type': 'function',
                            'function': {'name': c.name, 'arguments': json.dumps(c.input)},
                            **({'extra_content': c.extra} if c.extra else {}),
                        }
                        for c in m['tool_calls']
                    ]
                out.append(msg)
            else:
                for r in m['results']:
                    out.append({'role': 'tool', 'tool_call_id': r['id'], 'content': r['content']})
        return out

    def _post(self, payload: dict) -> dict:
        for attempt in range(self.retries + 1):
            resp = self.http.post('/chat/completions', json=payload)
            if resp.status_code in (429, 500, 502, 503) and attempt < self.retries:
                wait = float(resp.headers.get('retry-after') or 2 ** (attempt + 1))
                time.sleep(min(wait, 30))
                continue
            resp.raise_for_status()
            return resp.json()
        raise RuntimeError('unreachable')

    def complete(self, system, messages, tools, max_tokens) -> LLMResponse:
        data = self._post(
            {
                'model': self.model,
                'messages': self._convert(system, messages),
                'tools': self._tools(tools),
                'tool_choice': 'auto',
                'max_tokens': max_tokens,
                'temperature': 0,
            }
        )
        choice = data['choices'][0]
        msg = choice['message']
        calls = []
        for i, c in enumerate(msg.get('tool_calls') or []):
            raw = c['function'].get('arguments') or '{}'
            try:
                args = json.loads(raw) if isinstance(raw, str) else dict(raw)
            except json.JSONDecodeError:
                args = {}
            calls.append(
                ToolCallReq(
                    c.get('id') or f'call_{i}', c['function']['name'], args, c.get('extra_content')
                )
            )
        usage = data.get('usage') or {}
        return LLMResponse(
            text=(msg.get('content') or '').strip(),
            tool_calls=calls,
            stop_reason='tool_use' if calls else 'end',
            input_tokens=usage.get('prompt_tokens', 0),
            output_tokens=usage.get('completion_tokens', 0),
        )


def build_backend(settings: Settings) -> Backend:
    if settings.provider == 'anthropic':
        return AnthropicBackend(settings.model, settings.api_key)
    return OpenAICompatBackend(settings.model, settings.base_url, settings.api_key)
