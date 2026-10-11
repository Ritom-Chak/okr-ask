from fastapi.testclient import TestClient

from nlq.agent import ask
from nlq.api import create_app
from nlq.config import Settings
from nlq.llm import LLMResponse, ToolCallReq


class FakeBackend:
    """Scripted backend: returns queued LLMResponse objects and records each call."""

    def __init__(self, script):
        self.script, self.calls = list(script), []

    def complete(self, system, messages, tools, max_tokens):
        self.calls.append({'system': system, 'messages': list(messages), 'tools': tools})
        return self.script.pop(0)


def tool_use(name, args, id_='t1'):
    return LLMResponse(text='', tool_calls=[ToolCallReq(id_, name, args)], stop_reason='tool_use',
                       input_tokens=100, output_tokens=20)


def final(text):
    return LLMResponse(text=text, stop_reason='end', input_tokens=150, output_tokens=30)


def test_agent_runs_tool_then_answers(ctx):
    client = FakeBackend([tool_use('count_projects', {'group_by': 'health'}), final('57 Healthy.')])
    res = ask(client, ctx, 'How many projects are healthy?')
    assert res.answer == '57 Healthy.'
    assert [c['name'] for c in res.tool_calls] == ['count_projects']
    assert res.input_tokens == 250 and res.output_tokens == 50 and res.iterations == 2
    # the tool result went back to the model
    sent = client.calls[1]['messages'][-1]['results'][0]
    assert sent['id'] == 't1' and '"Healthy"' in sent['content'] and not sent['is_error']
    assert client.calls[0]['tools'] and 'Today in this organization' in client.calls[0]['system']


def test_agent_reports_tool_errors_to_model(ctx):
    client = FakeBackend([tool_use('get_project', {}), final('Which project?')])
    res = ask(client, ctx, 'Tell me about the project')
    assert client.calls[1]['messages'][-1]['results'][0]['is_error'] is True
    assert res.answer == 'Which project?'


def test_agent_stops_at_iteration_limit(ctx):
    ctx.settings.max_iterations = 2
    client = FakeBackend([tool_use('count_projects', {'group_by': 'health'})] * 2)
    res = ask(client, ctx, 'loop')
    assert res.stop_reason == 'max_iterations'
    ctx.settings.max_iterations = 8


def test_api_ask_and_health(ctx, tmp_path):
    settings = Settings(log_path=str(tmp_path / 'ask.jsonl'))
    client = FakeBackend([tool_use('count_projects', {'group_by': 'health'}), final('Done.')])
    app = create_app(settings, client=client, engine=ctx.engine)
    http = TestClient(app)
    body = http.post('/ask', json={'question': 'How many projects by health?'}).json()
    assert body['answer'] == 'Done.' and body['tool_calls'][0]['name'] == 'count_projects'
    assert (tmp_path / 'ask.jsonl').read_text().count('\n') == 1
    assert http.get('/health').json()['database'] == 'up'
    assert len(http.get('/tools').json()) == 9
    assert http.post('/ask', json={'question': 'x'}).status_code == 422


def test_api_without_key_or_db_is_clear():
    http = TestClient(create_app(Settings()))
    assert http.post('/ask', json={'question': 'hello there'}).status_code == 503
    health = http.get('/health').json()
    assert health['status'] == 'degraded' and health['provider'] == 'openai_compatible'


def test_chat_page_and_text_format(ctx, tmp_path):
    settings = Settings(log_path=str(tmp_path / 'ask.jsonl'))
    client = FakeBackend([final('**57** healthy projects.')])
    http = TestClient(create_app(settings, client=client, engine=ctx.engine))
    page = http.get('/')
    assert page.status_code == 200 and 'okr-ask' in page.text and '/ask' in page.text
    text = http.post('/ask?format=text', json={'question': 'How many healthy?'})
    assert text.headers['content-type'].startswith('text/plain') and text.text == '**57** healthy projects.'
    assert http.post('/ask?format=xml', json={'question': 'How many healthy?'}).status_code == 422
