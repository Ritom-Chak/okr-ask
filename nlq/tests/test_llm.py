import json
from types import SimpleNamespace as NS

import httpx
import pytest

from nlq.config import Settings
from nlq.llm import AnthropicBackend, LLMResponse, OpenAICompatBackend, ToolCallReq, build_backend

TOOLS = [{'name': 'count_projects', 'description': 'd',
          'input_schema': {'type': 'object', 'properties': {}}}]
HISTORY = [
    {'role': 'user', 'text': 'how many?'},
    {'role': 'assistant', 'text': 'checking', 'tool_calls': [ToolCallReq('c1', 'count_projects', {'group_by': 'health'})]},
    {'role': 'tool', 'results': [{'id': 'c1', 'name': 'count_projects', 'content': '{"total": 100}', 'is_error': False}]},
]


def backend_with(handler, **kw):
    return OpenAICompatBackend('m', 'http://llm.test/v1', 'KEY', transport=httpx.MockTransport(handler), **kw)


def test_openai_request_shape_and_tool_call_parse():
    seen = {}

    def handler(request):
        seen['url'], seen['auth'], seen['body'] = str(request.url), request.headers['authorization'], json.loads(request.content)
        return httpx.Response(200, json={
            'choices': [{'message': {'content': None, 'tool_calls': [
                {'id': 'x1', 'type': 'function',
                 'function': {'name': 'count_projects', 'arguments': '{"group_by": "health"}'}}]},
                'finish_reason': 'tool_calls'}],
            'usage': {'prompt_tokens': 11, 'completion_tokens': 3}})

    out = backend_with(handler).complete('SYS', HISTORY[:1], TOOLS, 500)
    assert seen['url'] == 'http://llm.test/v1/chat/completions' and seen['auth'] == 'Bearer KEY'
    body = seen['body']
    assert body['messages'][0] == {'role': 'system', 'content': 'SYS'}
    assert body['tools'][0]['function']['parameters'] == TOOLS[0]['input_schema']
    assert out.stop_reason == 'tool_use' and out.tool_calls == [ToolCallReq('x1', 'count_projects', {'group_by': 'health'})]
    assert (out.input_tokens, out.output_tokens) == (11, 3)


def test_openai_history_conversion():
    msgs = OpenAICompatBackend._convert('S', HISTORY)
    assert msgs[2]['tool_calls'][0]['function']['arguments'] == '{"group_by": "health"}'
    assert msgs[3] == {'role': 'tool', 'tool_call_id': 'c1', 'content': '{"total": 100}'}


def test_openai_final_text_and_bad_arguments():
    def handler(request):
        return httpx.Response(200, json={'choices': [{'message': {'content': ' 57 healthy '}}]})

    out = backend_with(handler).complete('S', HISTORY[:1], TOOLS, 100)
    assert out.text == '57 healthy' and out.stop_reason == 'end'

    def bad(request):
        return httpx.Response(200, json={'choices': [{'message': {'tool_calls': [
            {'id': 'a', 'function': {'name': 'count_projects', 'arguments': '{oops'}}]}}]})

    assert backend_with(bad).complete('S', HISTORY[:1], TOOLS, 100).tool_calls[0].input == {}


def test_openai_retries_on_429_then_fails_on_4xx(monkeypatch):
    monkeypatch.setattr('nlq.llm.time.sleep', lambda s: None)
    calls = {'n': 0}

    def handler(request):
        calls['n'] += 1
        if calls['n'] < 3:
            return httpx.Response(429, headers={'retry-after': '1'})
        return httpx.Response(200, json={'choices': [{'message': {'content': 'ok'}}]})

    assert backend_with(handler).complete('S', HISTORY[:1], TOOLS, 10).text == 'ok' and calls['n'] == 3
    with pytest.raises(httpx.HTTPStatusError):
        backend_with(lambda r: httpx.Response(401)).complete('S', HISTORY[:1], TOOLS, 10)


def test_anthropic_conversion_and_parse():
    sent = {}

    class Msgs:
        def create(self, **kw):
            sent.update(kw)
            return NS(stop_reason='tool_use', usage=NS(input_tokens=7, output_tokens=2),
                      content=[NS(type='text', text='hm'),
                               NS(type='tool_use', id='tu1', name='count_projects', input={'group_by': 'health'})])

    out = AnthropicBackend('claude-x', client=NS(messages=Msgs())).complete('S', HISTORY, TOOLS, 50)
    assert sent['system'] == 'S' and sent['model'] == 'claude-x'
    assert sent['messages'][1]['content'][1] == {'type': 'tool_use', 'id': 'c1', 'name': 'count_projects', 'input': {'group_by': 'health'}}
    assert sent['messages'][2]['content'][0]['type'] == 'tool_result'
    assert out.tool_calls[0].id == 'tu1' and out.stop_reason == 'tool_use' and out.input_tokens == 7


def test_settings_from_env(monkeypatch):
    for k in ('NLQ_PROVIDER', 'NLQ_MODEL', 'NLQ_BASE_URL', 'NLQ_API_KEY', 'ANTHROPIC_API_KEY'):
        monkeypatch.delenv(k, raising=False)
    s = Settings.from_env()
    assert s.provider == 'openai_compatible' and 'mistral' in s.base_url and s.api_key is None
    monkeypatch.setenv('NLQ_API_KEY', 'k1')
    assert Settings.from_env().api_key == 'k1'
    monkeypatch.setenv('NLQ_PROVIDER', 'anthropic')
    monkeypatch.setenv('ANTHROPIC_API_KEY', 'ak')
    monkeypatch.delenv('NLQ_API_KEY')
    a = Settings.from_env()
    assert a.model.startswith('claude') and a.api_key == 'ak'
    monkeypatch.setenv('NLQ_PROVIDER', 'bogus')
    with pytest.raises(ValueError):
        Settings.from_env()


def test_build_backend_picks_class():
    assert isinstance(build_backend(Settings(api_key='k')), OpenAICompatBackend)
    assert isinstance(build_backend(Settings(provider='anthropic', model='c', api_key='k')), AnthropicBackend)


def test_gemini_style_extras_round_trip_and_empty_required_dropped():
    seen = {}

    def handler(request):
        seen['body'] = json.loads(request.content)
        return httpx.Response(200, json={'choices': [{'message': {'tool_calls': [
            {'id': 'g1', 'function': {'name': 'count_projects', 'arguments': '{}'},
             'extra_content': {'google': {'thought_signature': 'SIG'}}}]}}]})

    b = backend_with(handler)
    out = b.complete('S', HISTORY[:1], [{**TOOLS[0], 'input_schema': {'type': 'object', 'properties': {}, 'required': []}}], 10)
    assert 'required' not in seen['body']['tools'][0]['function']['parameters']
    assert out.tool_calls[0].extra == {'google': {'thought_signature': 'SIG'}}
    sent = OpenAICompatBackend._convert('S', [{'role': 'assistant', 'text': '', 'tool_calls': out.tool_calls}])
    assert sent[1]['tool_calls'][0]['extra_content']['google']['thought_signature'] == 'SIG'
