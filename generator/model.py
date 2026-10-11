from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, time
from typing import Any


def dt(value) -> datetime | None:
    """Date or datetime to a datetime at midnight (MySQL DATETIME columns)."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    return datetime.combine(value, time(0, 0))


class Dataset:
    """In-memory tables. Keys are MySQL table names as TypeORM creates them."""

    # Order the loader inserts tables in (parents before children).
    LOAD_ORDER = [
        'org_unit',
        'user',
        'focus_area',
        'strategy',
        'goal',
        'objective',
        'key_result',
        'initiative',
        'initiative_strategies_strategy',
        'initiative_key_results_key_result',
        'project',
        'project_stat',
        'project_initiatives_initiative',
        'milestone',
        'deliverable',
        'approval',
        'comment',
        'assignee',
    ]

    def __init__(self) -> None:
        self.tables: dict[str, list[dict[str, Any]]] = defaultdict(list)
        self._next_id: dict[str, int] = defaultdict(lambda: 1)
        # Ground truth for evaluation (not loaded into the app database).
        self.project_scenarios: list[dict[str, Any]] = []
        self.health_timeline: list[dict[str, Any]] = []
        self.comment_truth: list[dict[str, Any]] = []
        self.histories: dict[int, Any] = {}

    def add(self, table: str, **row) -> dict[str, Any]:
        """Append a row with an auto-increment id."""
        row['id'] = self._next_id[table]
        self._next_id[table] += 1
        self.tables[table].append(row)
        return row

    def link(self, table: str, **row) -> None:
        """Append a row to a junction table (no id column)."""
        self.tables[table].append(row)

    def count(self, table: str) -> int:
        return len(self.tables[table])

    def summary(self) -> dict[str, int]:
        return {name: len(self.tables[name]) for name in self.LOAD_ORDER}


def audit(created: date | datetime, updated: date | datetime | None = None) -> dict:
    """Standard timestamp columns shared by every table."""
    c = dt(created)
    return {'createdAt': c, 'updatedAt': dt(updated) or c, 'deletedAt': None}
