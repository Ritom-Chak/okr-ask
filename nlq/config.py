from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import date
from urllib.parse import quote_plus


def _env(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name)
    return value if value not in (None, '') else default


@dataclass
class Settings:
    # 'openai_compatible' (Mistral, Groq, OpenRouter, Gemini, Ollama ...) or 'anthropic'
    provider: str = 'openai_compatible'
    model: str = 'mistral-small-latest'
    base_url: str = 'https://api.mistral.ai/v1'
    # "Today" inside the fictional organization. Must match the generator's --as-of.
    as_of: date = date(2026, 10, 11)
    max_iterations: int = 8
    max_tokens: int = 1500
    row_limit: int = 100
    default_limit: int = 25
    query_timeout_ms: int = 5000
    log_path: str = 'data/logs/ask.jsonl'
    database_url: str | None = None
    api_key: str | None = field(default=None, repr=False)

    @classmethod
    def from_env(cls) -> 'Settings':
        s = cls()
        s.provider = _env('NLQ_PROVIDER', s.provider)
        if s.provider not in ('anthropic', 'openai_compatible'):
            raise ValueError('NLQ_PROVIDER must be "anthropic" or "openai_compatible"')
        if s.provider == 'anthropic':
            s.model = 'claude-sonnet-5-5'
        s.model = _env('NLQ_MODEL', s.model)
        s.base_url = _env('NLQ_BASE_URL', s.base_url)
        if _env('NLQ_AS_OF'):
            s.as_of = date.fromisoformat(_env('NLQ_AS_OF'))
        s.max_iterations = int(_env('NLQ_MAX_ITERATIONS', str(s.max_iterations)))
        s.log_path = _env('NLQ_LOG_PATH', s.log_path)
        s.api_key = _env('NLQ_API_KEY') or (
            _env('ANTHROPIC_API_KEY') if s.provider == 'anthropic' else None
        )

        user = _env('DB_READONLY_USER')
        password = _env('DB_READONLY_PASSWORD')
        if user and password:
            host = _env('DB_HOST', 'localhost')
            port = _env('DB_PORT', '3306')
            name = _env('DB_NAME', 'okr_ask')
            s.database_url = (
                f'mysql+pymysql://{quote_plus(user)}:{quote_plus(password)}@{host}:{port}/{name}'
            )
        return s
