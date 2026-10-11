"""REST API: POST /ask, GET /health, GET /tools."""

from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.engine import Engine

from .agent import ask
from .config import Settings
from .db import make_engine
from .llm import build_backend
from .tools import Ctx, tool_specs


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)


class ToolCall(BaseModel):
    name: str
    input: dict
    returned: int | None = None
    ms: int
    exception: str | None = None


class AskResponse(BaseModel):
    answer: str
    tool_calls: list[ToolCall]
    input_tokens: int
    output_tokens: int
    iterations: int
    latency_ms: int
    stop_reason: str
    model: str


def _log(path: str, entry: dict) -> None:
    try:
        os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
        with open(path, 'a', encoding='utf-8') as f:
            f.write(json.dumps(entry, default=str) + '\n')
    except OSError:
        pass  # logging must never break an answer


def create_app(
    settings: Settings | None = None, client: Any = None, engine: Engine | None = None
) -> FastAPI:
    settings = settings or Settings.from_env()
    app = FastAPI(title='okr-ask NLQ service', version='0.1.0')
    state: dict[str, Any] = {'client': client, 'engine': engine}

    def get_engine() -> Engine:
        if state['engine'] is None:
            if not settings.database_url:
                raise HTTPException(
                    503, 'Set DB_READONLY_USER and DB_READONLY_PASSWORD (see README).'
                )
            state['engine'] = make_engine(settings.database_url, settings.query_timeout_ms)
        return state['engine']

    def get_client() -> Any:
        if state['client'] is None:
            if not settings.api_key and 'localhost' not in settings.base_url \
                    and 'host.docker.internal' not in settings.base_url:
                raise HTTPException(503, 'Set NLQ_API_KEY in .env (see README).')
            state['client'] = build_backend(settings)
        return state['client']

    @app.get('/', response_class=HTMLResponse, include_in_schema=False)
    def chat_page() -> str:
        return (Path(__file__).parent / 'static' / 'index.html').read_text(encoding='utf-8')

    @app.get('/health')
    def health() -> dict:
        info = {
            'status': 'ok',
            'provider': settings.provider,
            'model': settings.model,
            'asOf': settings.as_of.isoformat(),
            'apiKeyConfigured': bool(settings.api_key or state['client']),
        }
        try:
            with get_engine().connect() as conn:
                conn.execute(text('SELECT 1'))
            info['database'] = 'up'
        except HTTPException as exc:
            info.update(status='degraded', database=exc.detail)
        except Exception as exc:  # noqa: BLE001
            info.update(status='degraded', database=f'down: {type(exc).__name__}')
        return info

    @app.get('/tools')
    def tools() -> list[dict]:
        return [{'name': t['name'], 'description': t['description']} for t in tool_specs()]

    @app.post('/ask', response_model=AskResponse)
    def ask_endpoint(body: AskRequest, format: str = Query('json', pattern='^(json|text)$')):
        ctx = Ctx(get_engine(), settings)
        started = datetime.now(timezone.utc)
        t0 = time.perf_counter()
        try:
            result = ask(get_client(), ctx, body.question)
        except HTTPException:
            raise
        except Exception as exc:  # noqa: BLE001
            _log(settings.log_path, {'at': started.isoformat(), 'question': body.question,
                                     'error': f'{type(exc).__name__}: {exc}'})
            detail = f'Model call failed: {type(exc).__name__}'
            if isinstance(exc, httpx.HTTPStatusError):
                detail += f' ({exc.response.status_code}) {exc.response.text[:300]}'
            raise HTTPException(502, detail) from exc
        response = AskResponse(**result.__dict__)
        _log(
            settings.log_path,
            {'at': started.isoformat(), 'question': body.question,
             'wall_ms': round((time.perf_counter() - t0) * 1000), **response.model_dump()},
        )
        if format == 'text':
            return PlainTextResponse(response.answer)
        return response

    return app


def app_factory() -> FastAPI:  # uvicorn --factory nlq.api:app_factory
    return create_app()
