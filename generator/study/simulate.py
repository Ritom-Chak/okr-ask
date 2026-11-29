"""Simulates projects from hidden causes. Nothing here reads the health rules.

Flow for one project:
1. Draw static facts (dates, team size, budget) and which hidden causes it carries.
2. Decide whether it goes wrong, from the causes plus noise (or from nowhere: a surprise).
3. Decide the trouble start week (cause start plus a delay).
4. Walk week by week and record only what a tool could see (WeekEvent).
5. features_at() turns events up to week t into features. It gets a slice of the events,
   so it cannot use the future. A test checks this.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from datetime import date, timedelta

from .. import comments as comment_text
from .defs import (
    BASE_CAUSE_PROB,
    CAUSES,
    FAIL_WEIGHT,
    FIRST_SNAPSHOT_WEEK,
    HORIZON_WEEKS,
    SENTIMENT_DROP,
    StudyConfig,
)

PEOPLE = ['Asha', 'Ben', 'Chen', 'Dina', 'Eli', 'Farah', 'Gita', 'Hugo']
TEAMS = ['Platform team', 'Vendor X', 'Legal', 'Finance', 'Security', 'Data team']
TOPIC_FOR_CAUSE = {
    'team_stress': 'resources',
    'scope_creep': 'scope',
    'dependency_delay': 'approvals',
    'budget_pressure': 'budget',
}


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def poisson(rng: random.Random, lam: float) -> int:
    """Small-lambda Poisson draw (Knuth)."""
    if lam <= 0:
        return 0
    limit, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= limit:
            return k
        k += 1


@dataclass
class Cause:
    strength: float
    onset_week: int
    recover_week: int | None = None


@dataclass
class WeekEvent:
    """What a tool could see at the end of one week."""

    week: int
    n_comments: int
    observed_scores: list
    overdue_milestones: int
    overdue_deliverables: int
    overdue_actions: int
    pending_approvals: int
    oldest_pending_days: int
    end_date_changes: int
    slip_days_added: int
    budget_burn_ratio: float
    progress_pct: float
    assignee_changes: int


@dataclass
class Comment:
    week: int
    created: date
    message: str
    topic: str
    intended: float
    observed: float


@dataclass
class ProjectSim:
    project_id: int
    start: date
    duration_weeks: int
    planned_end: date
    team_size: int
    planned_budget: float
    causes: dict
    went_wrong: bool
    surprise: bool
    late: bool
    over_budget: bool
    final_end: date
    final_spend: float
    trouble_week: int | None
    events: list = field(default_factory=list)
    comments: list = field(default_factory=list)

    @property
    def trouble_date(self) -> date | None:
        if self.trouble_week is None:
            return None
        return self.start + timedelta(days=7 * self.trouble_week)


def intensity(cfg: StudyConfig, cause: Cause | None, week: int) -> float:
    """How strongly a cause shows in the signs at a given week (0 to 1)."""
    if cause is None or week < cause.onset_week:
        return 0.0
    if cfg.variant == 'alt':
        ramp = 1.0 / (1.0 + math.exp(-(week - cause.onset_week - 2.0)))
    else:
        ramp = min(1.0, (week - cause.onset_week + 1) / 4.0)
    if cause.recover_week is not None and week >= cause.recover_week:
        ramp *= max(0.0, 1.0 - (week - cause.recover_week + 1) / 3.0)
    return min(1.0, cause.strength * ramp * cfg.signal_strength)


def simulate_project(cfg: StudyConfig, project_id: int) -> ProjectSim:
    rng = random.Random(f'{cfg.seed}-project-{project_id}')

    span_weeks = (cfg.start_to - cfg.start_from).days // 7
    start = cfg.start_from + timedelta(days=7 * rng.randint(0, span_weeks))
    duration = rng.randint(12, 40)
    planned_end = start + timedelta(days=7 * duration)
    team_size = rng.randint(3, 10)
    planned_budget = round(math.exp(rng.gauss(11.5, 0.6)), -2)
    size_z = ((team_size - 6.5) / 2.3 + (duration - 26) / 8.0) / 2.0

    # 1. Hidden causes
    causes: dict[str, Cause] = {}
    for name in CAUSES:
        if rng.random() < BASE_CAUSE_PROB[name] * (1 + 0.15 * size_z):
            causes[name] = Cause(
                strength=0.35 + 0.65 * rng.betavariate(2, 2),
                onset_week=rng.randint(2, max(3, duration - 8)),
            )

    # 2. Does it go wrong?
    surprise = False
    if causes:
        weights = FAIL_WEIGHT[cfg.variant]
        push = max(weights[c] * s.strength for c, s in causes.items())
        z = (
            -2.3 + 2.6 * push + 0.5 * (len(causes) - 1) + 0.35 * size_z
            + 0.6 * cfg.noise * rng.gauss(0, 1)
        )
        went_wrong = rng.random() < sigmoid(z)
    else:
        went_wrong = rng.random() < 0.5 * cfg.surprise_rate
        surprise = went_wrong

    # Healthy projects: causes fade, and some show a short episode anyway (false alarms).
    if not went_wrong:
        for c in causes.values():
            if rng.random() < 0.8:
                c.recover_week = c.onset_week + rng.randint(3, 9)
        if not causes and rng.random() < cfg.false_alarm_rate:
            name = rng.choice(CAUSES)
            onset = rng.randint(2, max(3, duration - 8))
            causes[name] = Cause(0.5 + 0.5 * rng.random(), onset, onset + rng.randint(3, 8))

    # 3. Trouble start week and final outcome
    trouble_week = None
    late = over_budget = False
    if went_wrong:
        if surprise:
            trouble_week = rng.randint(max(6, int(0.3 * duration)), duration - 1)
        else:
            first_onset = min(c.onset_week for c in causes.values())
            delay_weeks = math.ceil(rng.randint(*cfg.delay_days) / 7)
            trouble_week = min(first_onset + delay_weeks, duration - 1)
        trouble_week = max(trouble_week, FIRST_SNAPSHOT_WEEK + 1)
        p_over = 0.25 + (0.5 if 'budget_pressure' in causes else 0.0)
        over_budget = rng.random() < p_over
        late = (not over_budget) or rng.random() < 0.5
    final_end = planned_end + timedelta(days=7 * rng.randint(1, 8)) if late else (
        planned_end - timedelta(days=7 * rng.randint(0, 2))
    )
    if over_budget:
        final_spend = round(planned_budget * rng.uniform(1.06, 1.45), 2)
    else:
        final_spend = round(planned_budget * rng.uniform(0.8, 1.0), 2)

    sim = ProjectSim(
        project_id=project_id, start=start, duration_weeks=duration, planned_end=planned_end,
        team_size=team_size, planned_budget=planned_budget, causes=causes, went_wrong=went_wrong,
        surprise=surprise, late=late, over_budget=over_budget, final_end=final_end,
        final_spend=final_spend, trouble_week=trouble_week,
    )
    _walk_weeks(cfg, sim, rng)
    return sim


def _walk_weeks(cfg: StudyConfig, sim: ProjectSim, rng: random.Random) -> None:
    """Record the weekly signs. A project that goes wrong is walked until just before trouble."""
    D = sim.duration_weeks
    last_week = (sim.trouble_week - 1) if sim.trouble_week is not None else D - 1
    drop = SENTIMENT_DROP[cfg.variant]
    noise = cfg.noise

    n_ms = rng.randint(3, 8)
    ms_due = [max(1, round((k + 1) * D / (n_ms + 1))) for k in range(n_ms)]
    n_dl = 2 * n_ms
    dl_due = [max(1, round((k + 1) * D / (n_dl + 1))) for k in range(n_dl)]
    ms_delay: dict[int, int] = {}
    dl_delay: dict[int, int] = {}
    approvals: list[tuple[int, int]] = []  # (request day, days to approve)
    cumulative_slip = 0
    dominant = None

    for w in range(0, last_week + 1):
        I = {c: intensity(cfg, sim.causes.get(c), w) for c in CAUSES}
        stress, scope = I['team_stress'], I['scope_creep']
        dep, budget = I['dependency_delay'], I['budget_pressure']

        # Milestones and deliverables: the delay is drawn when they fall due.
        for k, due in enumerate(ms_due):
            if due == w:
                ms_delay[k] = poisson(rng, noise * (0.1 + 2.2 * (0.6 * dep + 0.4 * scope)))
        for k, due in enumerate(dl_due):
            if due == w:
                dl_delay[k] = poisson(rng, noise * (0.15 + 1.6 * (0.5 * dep + 0.3 * scope + 0.2 * stress)))
        overdue_ms = sum(1 for k, due in enumerate(ms_due) if k in ms_delay and 0 < w - due <= ms_delay[k])
        overdue_dl = sum(1 for k, due in enumerate(dl_due) if k in dl_delay and 0 < w - due <= dl_delay[k])

        # Approvals are requested every 4 weeks and take longer when dependencies hurt.
        if w >= 4 and w % 4 == 0:
            approvals.append((7 * w, round(1 + rng.expovariate(1.0 / (2 + 20 * dep + 4 * scope)))))
        pending = [(req, days) for req, days in approvals if req <= 7 * w < req + days]
        oldest = max((7 * w - req for req, _ in pending), default=0)

        changes = poisson(rng, 0.03 + 0.55 * scope)
        slip = sum(rng.randint(3, 14) for _ in range(changes))
        cumulative_slip += slip

        # Comments: tone falls with the causes; each comment is also seen through a noisy scorer.
        mean_tone = 0.30 - sum(drop[c] * I[c] for c in CAUSES)
        n_comments = poisson(rng, 0.3 * sim.team_size)
        observed = []
        for _ in range(n_comments):
            intended = clamp(rng.gauss(mean_tone, 0.32 * noise), -1.0, 1.0)
            seen = clamp(intended + rng.gauss(0, cfg.sentiment_noise), -1.0, 1.0)
            observed.append(round(seen, 3))
            dominant = max(CAUSES, key=lambda c: I[c]) if max(I.values()) > 0.15 else None
            text, topic = comment_text.make_comment(
                rng, intended, f'Project {sim.project_id}', rng.choice(TEAMS), rng.choice(PEOPLE),
                TOPIC_FOR_CAUSE.get(dominant) if dominant else None,
            )
            sim.comments.append(Comment(
                week=w, created=sim.start + timedelta(days=7 * w + rng.randint(0, 6)),
                message=text, topic=topic, intended=round(intended, 3), observed=round(seen, 3),
            ))

        sim.events.append(WeekEvent(
            week=w,
            n_comments=n_comments,
            observed_scores=observed,
            overdue_milestones=overdue_ms,
            overdue_deliverables=overdue_dl,
            overdue_actions=poisson(rng, 0.25 + 2.2 * stress + 1.0 * scope + 0.5 * dep),
            pending_approvals=len(pending),
            oldest_pending_days=oldest,
            end_date_changes=changes,
            slip_days_added=slip,
            budget_burn_ratio=round((1 + 0.45 * budget + 0.12 * scope) * (1 + rng.gauss(0, 0.05 * noise)), 3),
            progress_pct=round(clamp(
                100 * (w / D) * (1 - 0.25 * dep - 0.2 * scope - 0.1 * stress) + rng.gauss(0, 2 * noise), 0, 100), 1),
            assignee_changes=poisson(rng, 0.08 + 0.9 * stress + 0.2 * scope),
        ))


def _mean(values: list) -> float | None:
    return sum(values) / len(values) if values else None


def features_at(sim_static: dict, events: list) -> dict:
    """Features for the snapshot at the last event's week, from events up to that week only."""
    t = events[-1].week
    last = events[-1]
    recent = events[-HORIZON_WEEKS:]
    previous = events[-2 * HORIZON_WEEKS:-HORIZON_WEEKS]
    now_scores = [s for e in recent for s in e.observed_scores]
    before_scores = [s for e in previous for s in e.observed_scores]
    now_mean, before_mean = _mean(now_scores), _mean(before_scores)
    return {
        'weeks_elapsed': t,
        'elapsed_frac': round(t / sim_static['duration_weeks'], 3),
        'team_size': sim_static['team_size'],
        'log_planned_budget': round(math.log(sim_static['planned_budget']), 3),
        'overdue_milestones': last.overdue_milestones,
        'overdue_deliverables': last.overdue_deliverables,
        'overdue_actions': last.overdue_actions,
        'pending_approvals': last.pending_approvals,
        'oldest_pending_approval_days': last.oldest_pending_days,
        'end_date_changes_4w': sum(e.end_date_changes for e in recent),
        'schedule_slip_days_total': sum(e.slip_days_added for e in events),
        'budget_burn_ratio': last.budget_burn_ratio,
        'progress_pct': last.progress_pct,
        'assignee_changes_4w': sum(e.assignee_changes for e in recent),
        'comment_count_4w': len(now_scores),
        'sent_mean_4w': None if now_mean is None else round(now_mean, 3),
        'sent_delta_4w': None if now_mean is None or before_mean is None else round(now_mean - before_mean, 3),
    }


def static_of(sim: ProjectSim) -> dict:
    """The facts a tool knows from the start (planned values only, never the outcome)."""
    return {
        'duration_weeks': sim.duration_weeks,
        'team_size': sim.team_size,
        'planned_budget': sim.planned_budget,
    }


def snapshots(sim: ProjectSim) -> list[dict]:
    """Weekly snapshot rows with the 4-week label. Rows at or after trouble start do not exist."""
    rows = []
    static = static_of(sim)
    for event in sim.events:
        t = event.week
        if t < FIRST_SNAPSHOT_WEEK:
            continue
        features = features_at(static, sim.events[: t + 1])
        label = 0
        if sim.trouble_week is not None and 1 <= sim.trouble_week - t <= HORIZON_WEEKS:
            label = 1
        rows.append({
            'project_id': sim.project_id,
            'week': t,
            'week_start': (sim.start + timedelta(days=7 * t)).isoformat(),
            **features,
            'y_4w': label,
        })
    return rows
