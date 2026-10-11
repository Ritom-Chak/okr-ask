from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass
class GenConfig:
    seed: int = 42
    # "Today" inside the fictional organization. Overdue and health are
    # evaluated against this date.
    as_of: date = date(2026, 10, 11)
    n_users: int = 800
    n_projects: int = 100
    years: tuple = (2025, 2026)
    # Share of key results, deliverables and projects left without an assignee,
    # so "unassigned" questions have answers.
    unassigned_key_result: float = 0.08
    unassigned_deliverable: float = 0.10
    unassigned_project: float = 0.04
