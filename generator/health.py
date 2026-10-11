"""Project health rules, ported from MyPrism's project dashboard service.

The original lives in ProjectDashboardService.getProjectHealth (Project service).
Rules, in order:

1. Status category ON HOLD, CANCELLED or NOT STARTED: no health.
2. COMPLETED: Healthy.
3. IN PROGRESS with no milestones, deliverables or active boards: no health.
4. No milestones and no deliverables: no health.
5. At Risk: budget risk (approved budget above total budget) or schedule risk
   (today is past the project's end date).
6. Needs Attention: any overdue deliverable, overdue milestone, overdue action
   or pending approval.
7. Otherwise Healthy.

Severity order used in the study: Healthy < Needs Attention < At Risk.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Optional

HEALTHY = 'Healthy'
NEEDS_ATTENTION = 'Needs Attention'
AT_RISK = 'At Risk'

NOT_STARTED = 'NOT STARTED'
IN_PROGRESS = 'IN PROGRESS'
ON_HOLD = 'ON HOLD'
COMPLETED = 'COMPLETED'
CANCELLED = 'CANCELLED'

DONE_DELIVERABLE_STATUSES = ('Completed', 'Approved')


@dataclass
class HealthInputs:
    """State of a project at one point in time."""

    status_category: str
    end_date: Optional[date]
    total_budget: Optional[float]
    approved_budget: Optional[float]
    n_milestones: int
    n_deliverables: int
    board_active: int
    overdue_milestones: bool
    overdue_deliverables: bool
    overdue_actions: bool
    pending_approvals: bool


@dataclass
class HealthResult:
    health: Optional[str]
    message: str


def compute_health(inp: HealthInputs, today: date) -> HealthResult:
    cat = inp.status_category

    if cat == ON_HOLD:
        return HealthResult(None, 'Project on hold.')
    if cat == CANCELLED:
        return HealthResult(None, 'Project cancelled.')
    if cat == COMPLETED:
        return HealthResult(HEALTHY, 'Project has been completed and closed.')
    if cat == NOT_STARTED:
        return HealthResult(None, 'Project has not started yet.')

    if cat == IN_PROGRESS:
        if not inp.n_milestones and not inp.n_deliverables and inp.board_active <= 0:
            return HealthResult(None, 'Project setup incomplete.')

    if not inp.n_deliverables and not inp.n_milestones:
        return HealthResult(None, 'Set the timeline, deliverables and milestones.')

    budget_risk = (
        cat == IN_PROGRESS
        and inp.total_budget is not None
        and inp.approved_budget is not None
        and inp.approved_budget > inp.total_budget
    )
    schedule_risk = inp.end_date is not None and today > inp.end_date

    if budget_risk and schedule_risk:
        return HealthResult(
            AT_RISK,
            'Project is at risk due to budget constraints and schedule delays.',
        )
    if budget_risk:
        return HealthResult(AT_RISK, 'Project is at risk due to budget constraints.')
    if schedule_risk:
        return HealthResult(AT_RISK, 'Progress is lagging.')

    od, om, oa, pa = (
        inp.overdue_deliverables,
        inp.overdue_milestones,
        inp.overdue_actions,
        inp.pending_approvals,
    )
    message = None
    if od and om and oa and pa:
        message = 'Project is in critical status with overdue items and pending approvals.'
    elif om and pa:
        message = 'Missed milestones and pending approvals are delaying execution.'
    elif od and om:
        message = 'Some milestones and deliverables require immediate attention.'
    elif od and oa:
        message = 'Overdue deliverables and actions are blocking progress.'
    else:
        critical = sum([od, om, oa, pa])
        if critical >= 3:
            message = 'Project requires immediate attention due to multiple delays.'
        elif oa and om:
            message = 'Critical milestones and overdue actions are blocking progress.'
        elif od:
            message = 'Overdue deliverables detected.'
        elif om:
            message = 'Critical milestone(s) missed and still open.'
        elif oa:
            message = 'Overdue actions are blocking project progress.'
        elif pa:
            message = 'Pending approval(s) delaying project execution.'

    if message:
        return HealthResult(NEEDS_ATTENTION, message)
    return HealthResult(HEALTHY, 'Project is on track.')


# ---------------------------------------------------------------------------
# Replaying health on generated rows
# ---------------------------------------------------------------------------


def _d(value) -> Optional[date]:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    return value


@dataclass
class ProjectHistory:
    """Everything needed to evaluate a project's health on any past date.

    Rows are the generated table rows (dicts). The extra fields hold facts that
    MyPrism keeps outside these tables (action counts, budget changes).
    """

    project: dict
    milestones: list = field(default_factory=list)
    deliverables: list = field(default_factory=list)
    approvals: list = field(default_factory=list)
    overdue_actions_from: Optional[date] = None
    overdue_actions_until: Optional[date] = None
    budget_breach_date: Optional[date] = None
    board_active: int = 1
    completion_date: Optional[date] = None


def category_at(h: ProjectHistory, t: date) -> Optional[str]:
    """Status category of the project on date t, or None if never tracked."""
    cat = h.project['statusCategory']
    start = _d(h.project['startDate'])
    if cat in (ON_HOLD, CANCELLED, NOT_STARTED):
        return None
    if start is None or t < start:
        return NOT_STARTED
    if cat == COMPLETED and h.completion_date is not None and t >= h.completion_date:
        return COMPLETED
    return IN_PROGRESS


def inputs_at(h: ProjectHistory, t: date) -> Optional[HealthInputs]:
    cat = category_at(h, t)
    if cat is None:
        return None

    overdue_m = False
    n_m = 0
    for m in h.milestones:
        created = _d(m['createdAt'])
        if created is not None and created > t:
            continue
        n_m += 1
        due = _d(m['dueDate'])
        achieved = _d(m['achievedDate'])
        done = achieved is not None and achieved <= t
        if due is not None and due < t and not done:
            overdue_m = True

    overdue_d = False
    n_d = 0
    for d in h.deliverables:
        created = _d(d['createdAt'])
        if created is not None and created > t:
            continue
        n_d += 1
        due = _d(d['dueDate'])
        finished = _d(d['endDate'])
        done = (
            d['status'] in DONE_DELIVERABLE_STATUSES
            and finished is not None
            and finished <= t
        )
        if due is not None and due < t and not done:
            overdue_d = True

    pending = False
    for a in h.approvals:
        created = _d(a['createdAt'])
        decided = _d(a['decidedAt'])
        if created <= t and (decided is None or decided > t):
            pending = True

    oa = h.overdue_actions_from is not None and t >= h.overdue_actions_from
    if oa and h.overdue_actions_until is not None and t >= h.overdue_actions_until:
        oa = False

    total = float(h.project['totalBudget'])
    approved = float(h.project['approvedBudget'])
    if h.budget_breach_date is not None and t < h.budget_breach_date:
        approved = total

    return HealthInputs(
        status_category=cat,
        end_date=_d(h.project['endDate']),
        total_budget=total,
        approved_budget=approved,
        n_milestones=n_m,
        n_deliverables=n_d,
        board_active=h.board_active,
        overdue_milestones=overdue_m,
        overdue_deliverables=overdue_d,
        overdue_actions=oa,
        pending_approvals=pending,
    )


def health_at(h: ProjectHistory, t: date) -> HealthResult:
    inp = inputs_at(h, t)
    if inp is None:
        return HealthResult(None, 'Not tracked.')
    return compute_health(inp, t)
