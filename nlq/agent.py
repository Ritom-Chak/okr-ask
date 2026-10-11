"""Claude tool-use loop."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any

from .config import Settings
from .llm import Backend
from .prompt import system_prompt
from .tools import Ctx, run_tool, tool_specs

MAX_TOOL_CHARS = 24000


@dataclass
class AskResult:
    answer: str
    tool_calls: list[dict] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    iterations: int = 0
    latency_ms: int = 0
    stop_reason: str = ''
    model: str = ''


def _clip(payload: dict) -> str:
    text = json.dumps(payload, default=str)
    if len(text) <= MAX_TOOL_CHARS:
        return text
    return json.dumps(
        {'error': 'Result too large. Narrow the filters or lower the limit.', 'chars': len(text)}
    )


def ask(backend: Backend, ctx: Ctx, question: str) -> AskResult:
    settings: Settings = ctx.settings
    started = time.perf_counter()
    messages: list[dict] = [{'role': 'user', 'text': question}]
    result = AskResult(answer='', model=settings.model)
    tools = tool_specs()
    system = system_prompt(settings.as_of)

    for _ in range(settings.max_iterations):
        result.iterations += 1
        response = backend.complete(system, messages, tools, settings.max_tokens)
        result.input_tokens += response.input_tokens
        result.output_tokens += response.output_tokens
        result.stop_reason = response.stop_reason

        if response.stop_reason != 'tool_use':
            result.answer = response.text
            break

        messages.append(
            {'role': 'assistant', 'text': response.text, 'tool_calls': response.tool_calls}
        )
        results = []
        for call in response.tool_calls:
            t0 = time.perf_counter()
            record: dict[str, Any] = {'name': call.name, 'input': call.input}
            try:
                output = run_tool(call.name, call.input, ctx)
                is_error = 'error' in output and len(output) <= 3
                record['returned'] = output.get('returned', output.get('matched'))
            except Exception as exc:  # tool failures go back to the model
                output, is_error = {'error': f'{type(exc).__name__}: {exc}'}, True
                record['exception'] = f'{type(exc).__name__}: {exc}'
            record['ms'] = round((time.perf_counter() - t0) * 1000)
            result.tool_calls.append(record)
            results.append(
                {'id': call.id, 'name': call.name, 'content': _clip(output), 'is_error': is_error}
            )
        messages.append({'role': 'tool', 'results': results})
    else:
        result.answer = 'I could not finish within the tool-call limit. Try a narrower question.'
        result.stop_reason = 'max_iterations'

    result.latency_ms = round((time.perf_counter() - started) * 1000)
    return result
