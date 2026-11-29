"""Definitions and knobs for the study dataset. Read this first.

Terms
-----
Hidden cause   A real problem nobody records directly (team stress, scope creep, dependency
               delay, budget pressure). It only appears in the data through its signs.
Signs          What a tool could actually see each week: comments and their tone, overdue
               items, approvals waiting, end-date changes, spend, people changing.
Went wrong     The project finishes after its planned end date, OR its final spend is above
               its planned budget.
Trouble start  For a project that went wrong: the first week the trouble is undeniable in the
               data. Prediction is always about this date.
Snapshot       One row per project per week. Its features use data up to that week only.
y_4w           1 if trouble starts within the next 4 weeks (1 to 4 weeks after the snapshot).
               Snapshots at or after the trouble start are dropped, because they would leak.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date

HORIZON_WEEKS = 4
FIRST_SNAPSHOT_WEEK = 4

CAUSES = ('team_stress', 'scope_creep', 'dependency_delay', 'budget_pressure')

# Chance that a project carries each cause (before the size adjustment).
BASE_CAUSE_PROB = {
    'team_stress': 0.28,
    'scope_creep': 0.22,
    'dependency_delay': 0.22,
    'budget_pressure': 0.18,
}

# How much each cause pushes a project toward going wrong, per variant.
FAIL_WEIGHT = {
    'standard': {'team_stress': 1.0, 'scope_creep': 1.1, 'dependency_delay': 0.9, 'budget_pressure': 0.8},
    'alt': {'team_stress': 0.8, 'scope_creep': 0.9, 'dependency_delay': 1.2, 'budget_pressure': 1.0},
}

# How much each cause lowers comment tone (stress, scope, dependency, budget), per variant.
SENTIMENT_DROP = {
    'standard': {'team_stress': 0.85, 'scope_creep': 0.35, 'dependency_delay': 0.45, 'budget_pressure': 0.25},
    'alt': {'team_stress': 0.55, 'scope_creep': 0.5, 'dependency_delay': 0.7, 'budget_pressure': 0.15},
}

# Feature columns in features_weekly.csv, in order. None of them is a hidden cause.
FEATURES = (
    'weeks_elapsed',
    'elapsed_frac',
    'team_size',
    'log_planned_budget',
    'overdue_milestones',
    'overdue_deliverables',
    'overdue_actions',
    'pending_approvals',
    'oldest_pending_approval_days',
    'end_date_changes_4w',
    'schedule_slip_days_total',
    'budget_burn_ratio',
    'progress_pct',
    'assignee_changes_4w',
    'comment_count_4w',
    'sent_mean_4w',
    'sent_delta_4w',
)


@dataclass(frozen=True)
class StudyConfig:
    seed: int = 42
    n_projects: int = 1500
    start_from: date = date(2025, 1, 6)
    start_to: date = date(2026, 6, 29)
    # Knobs
    signal_strength: float = 0.8      # how strongly causes move the signs (0 to 1)
    noise: float = 1.0                # random variation in the signs (1 is normal)
    delay_days: tuple = (14, 35)      # cause start to trouble start
    surprise_rate: float = 0.12       # no visible cause; failures from nowhere
    false_alarm_rate: float = 0.15    # healthy projects that show strong signs anyway
    sentiment_noise: float = 0.35     # stands in for an imperfect sentiment model
    variant: str = 'standard'         # 'alt' changes the shapes and weights (robustness test)


PRESETS = {
    'easy': dict(signal_strength=1.0, noise=0.6, surprise_rate=0.05, false_alarm_rate=0.05, sentiment_noise=0.2),
    'default': dict(),
    'hard': dict(signal_strength=0.55, noise=1.4, surprise_rate=0.2, false_alarm_rate=0.25, sentiment_noise=0.5),
    'alt_generator': dict(variant='alt', delay_days=(21, 49), signal_strength=0.75, noise=1.1),
}


def preset(name: str, **overrides) -> StudyConfig:
    """A named preset, with any knob overridden by keyword."""
    if name not in PRESETS:
        raise ValueError(f'unknown preset {name!r}; choose from {sorted(PRESETS)}')
    return replace(StudyConfig(), **{**PRESETS[name], **overrides})
