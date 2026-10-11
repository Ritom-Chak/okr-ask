from datetime import date, datetime

import pytest

from generator.health import (
    AT_RISK,
    CANCELLED,
    COMPLETED,
    HEALTHY,
    IN_PROGRESS,
    NEEDS_ATTENTION,
    NOT_STARTED,
    ON_HOLD,
    HealthInputs,
    ProjectHistory,
    compute_health,
    health_at,
)

TODAY = date(2026, 10, 11)


def inputs(**overrides) -> HealthInputs:
    base = dict(
        status_category=IN_PROGRESS,
        end_date=date(2027, 1, 31),
        total_budget=100.0,
        approved_budget=100.0,
        n_milestones=3,
        n_deliverables=5,
        board_active=1,
        overdue_milestones=False,
        overdue_deliverables=False,
        overdue_actions=False,
        pending_approvals=False,
    )
    base.update(overrides)
    return HealthInputs(**base)


@pytest.mark.parametrize('cat', [ON_HOLD, CANCELLED, NOT_STARTED])
def test_untracked_categories_have_no_health(cat):
    assert compute_health(inputs(status_category=cat), TODAY).health is None


def test_completed_is_healthy_even_with_overdue_items():
    result = compute_health(
        inputs(status_category=COMPLETED, overdue_milestones=True), TODAY
    )
    assert result.health == HEALTHY


def test_in_progress_without_any_setup_has_no_health():
    result = compute_health(
        inputs(n_milestones=0, n_deliverables=0, board_active=0), TODAY
    )
    assert result.health is None


def test_no_milestones_and_no_deliverables_has_no_health():
    result = compute_health(
        inputs(n_milestones=0, n_deliverables=0, board_active=2), TODAY
    )
    assert result.health is None


def test_on_track_is_healthy():
    assert compute_health(inputs(), TODAY).health == HEALTHY


def test_budget_overrun_is_at_risk():
    result = compute_health(inputs(approved_budget=120.0), TODAY)
    assert result.health == AT_RISK
    assert 'budget' in result.message


def test_past_end_date_is_at_risk():
    result = compute_health(inputs(end_date=date(2026, 10, 1)), TODAY)
    assert result.health == AT_RISK


def test_end_date_today_is_not_yet_at_risk():
    assert compute_health(inputs(end_date=TODAY), TODAY).health == HEALTHY


def test_at_risk_wins_over_needs_attention():
    result = compute_health(
        inputs(end_date=date(2026, 9, 1), overdue_deliverables=True), TODAY
    )
    assert result.health == AT_RISK


@pytest.mark.parametrize(
    'flag',
    [
        'overdue_milestones',
        'overdue_deliverables',
        'overdue_actions',
        'pending_approvals',
    ],
)
def test_any_single_flag_needs_attention(flag):
    assert compute_health(inputs(**{flag: True}), TODAY).health == NEEDS_ATTENTION


def test_all_flags_is_critical_message():
    result = compute_health(
        inputs(
            overdue_milestones=True,
            overdue_deliverables=True,
            overdue_actions=True,
            pending_approvals=True,
        ),
        TODAY,
    )
    assert result.health == NEEDS_ATTENTION
    assert 'critical' in result.message


# --- replaying history -----------------------------------------------------


def _dt(y, m, d):
    return datetime(y, m, d)


def history() -> ProjectHistory:
    project = {
        'statusCategory': IN_PROGRESS,
        'startDate': _dt(2026, 1, 1),
        'endDate': _dt(2026, 12, 31),
        'totalBudget': 100.0,
        'approvedBudget': 100.0,
    }
    milestones = [
        {
            'createdAt': _dt(2026, 1, 1),
            'dueDate': _dt(2026, 3, 1),
            'achievedDate': _dt(2026, 2, 27),
        },
        {
            'createdAt': _dt(2026, 1, 1),
            'dueDate': _dt(2026, 6, 1),
            'achievedDate': _dt(2026, 6, 20),  # finished 19 days late
        },
    ]
    deliverables = [
        {
            'createdAt': _dt(2026, 1, 1),
            'dueDate': _dt(2026, 4, 1),
            'status': 'Completed',
            'endDate': _dt(2026, 3, 30),
        }
    ]
    return ProjectHistory(
        project=project, milestones=milestones, deliverables=deliverables
    )


def test_history_is_healthy_before_first_miss():
    assert health_at(history(), date(2026, 5, 31)).health == HEALTHY


def test_history_needs_attention_while_milestone_is_late():
    assert health_at(history(), date(2026, 6, 10)).health == NEEDS_ATTENTION


def test_history_recovers_after_milestone_achieved():
    assert health_at(history(), date(2026, 6, 20)).health == HEALTHY


def test_history_not_tracked_before_start():
    assert health_at(history(), date(2025, 12, 1)).health is None


def test_history_budget_breach_date_turns_at_risk():
    h = history()
    h.project['approvedBudget'] = 130.0
    h.budget_breach_date = date(2026, 8, 1)
    assert health_at(h, date(2026, 7, 31)).health == HEALTHY
    assert health_at(h, date(2026, 8, 1)).health == AT_RISK


def test_history_overdue_actions_window():
    h = history()
    h.overdue_actions_from = date(2026, 8, 1)
    h.overdue_actions_until = date(2026, 8, 20)
    assert health_at(h, date(2026, 7, 31)).health == HEALTHY
    assert health_at(h, date(2026, 8, 10)).health == NEEDS_ATTENTION
    assert health_at(h, date(2026, 8, 20)).health == HEALTHY


def test_history_pending_approval_window():
    h = history()
    h.approvals = [
        {
            'createdAt': _dt(2026, 9, 1),
            'decidedAt': _dt(2026, 9, 10),
        }
    ]
    assert health_at(h, date(2026, 8, 31)).health == HEALTHY
    assert health_at(h, date(2026, 9, 5)).health == NEEDS_ATTENTION
    assert health_at(h, date(2026, 9, 10)).health == HEALTHY


def test_completed_project_is_healthy_after_completion():
    h = history()
    h.project['statusCategory'] = COMPLETED
    h.completion_date = date(2026, 9, 1)
    assert health_at(h, date(2026, 9, 2)).health == HEALTHY
    assert health_at(h, date(2026, 6, 10)).health == NEEDS_ATTENTION
