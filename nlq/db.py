"""Read-only database access with row limits and a query timeout."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine


def make_engine(url: str, timeout_ms: int = 5000) -> Engine:
    engine = create_engine(url, pool_pre_ping=True, pool_recycle=1800)
    if engine.dialect.name == 'mysql':

        @event.listens_for(engine, 'connect')
        def _set_timeout(dbapi_conn, _record):  # pragma: no cover - needs MySQL
            with dbapi_conn.cursor() as cur:
                cur.execute(f'SET SESSION MAX_EXECUTION_TIME={int(timeout_ms)}')

    return engine


def day(value: Any) -> str | None:
    """Date or datetime (or its string form) as YYYY-MM-DD."""
    if value is None:
        return None
    if isinstance(value, (datetime, date)):
        return value.strftime('%Y-%m-%d')
    return str(value)[:10]


def ts(d: date) -> str:
    """Bound parameter for date comparisons (works in MySQL and SQLite)."""
    return f'{d.isoformat()} 00:00:00'


@dataclass
class Result:
    rows: list[dict]
    truncated: bool


def query(engine: Engine, sql: str, params: dict | None = None, limit: int | None = None) -> Result:
    """Run a SELECT. Fetches limit+1 rows to know whether the result was cut."""
    with engine.connect() as conn:
        cursor = conn.execute(text(sql), params or {})
        keys = list(cursor.keys())
        fetched = cursor.fetchmany(limit + 1) if limit else cursor.fetchall()
    rows = [dict(zip(keys, r)) for r in fetched]
    truncated = bool(limit) and len(rows) > limit
    return Result(rows[:limit] if limit else rows, truncated)
