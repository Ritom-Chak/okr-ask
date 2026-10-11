"""Projects with milestones, deliverables, approvals, comments and planted scenarios.

Every tracked project is assigned a scenario. The scenario fixes when the
project's computed health changes (the "event") and how comment sentiment
behaves around it. Health itself is never typed in: the rows are generated and
then health is computed with the same rules as MyPrism (see health.py), so the
stored value and the ground truth always agree.
"""

from __future__ import annotations

from datetime import date, timedelta

from . import vocab
from .build import Context, clamp
from .health import (
    AT_RISK,
    COMPLETED,
    HEALTHY,
    IN_PROGRESS,
    NEEDS_ATTENTION,
    NOT_STARTED,
    ON_HOLD,
    CANCELLED,
    ProjectHistory,
    health_at,
)
from .model import audit, dt

# scenario -> (status category, weight out of 100)
SCENARIOS = {
    'stable_healthy': (IN_PROGRESS, 18),
    'early_warning_attention': (IN_PROGRESS, 11),
    'late_surprise_attention': (IN_PROGRESS, 4),
    'noisy_negative_healthy': (IN_PROGRESS, 5),
    'at_risk_budget': (IN_PROGRESS, 4),
    'at_risk_schedule': (IN_PROGRESS, 4),
    'recovering': (IN_PROGRESS, 3),
    'upcoming_attention': (IN_PROGRESS, 3),
    'completed_stable': (COMPLETED, 13),
    'completed_early_resolved': (COMPLETED, 8),
    'completed_late_resolved': (COMPLETED, 4),
    'completed_noisy': (COMPLETED, 3),
    'on_hold': (ON_HOLD, 5),
    'cancelled': (CANCELLED, 4),
    'not_started': (NOT_STARTED, 11),
}

EXPECTED_HEALTH = {
    'stable_healthy': HEALTHY,
    'early_warning_attention': NEEDS_ATTENTION,
    'late_surprise_attention': NEEDS_ATTENTION,
    'noisy_negative_healthy': HEALTHY,
    'at_risk_budget': AT_RISK,
    'at_risk_schedule': AT_RISK,
    'recovering': HEALTHY,
    'upcoming_attention': HEALTHY,
    'completed_stable': HEALTHY,
    'completed_early_resolved': HEALTHY,
    'completed_late_resolved': HEALTHY,
    'completed_noisy': HEALTHY,
    'on_hold': None,
    'cancelled': None,
    'not_started': None,
}

LOW_SENTIMENT = -0.55
TOPIC_FOR_CAUSE = {
    'milestone': 'schedule',
    'deliverable': 'quality',
    'approval': 'approvals',
    'action': 'resources',
    'budget': 'budget',
    'schedule': 'schedule',
}


def scenario_list(n: int, rng) -> list[str]:
    """Scenario per project, in proportion to SCENARIOS weights."""
    total = sum(w for _, w in SCENARIOS.values())
    raw = {k: n * w / total for k, (_, w) in SCENARIOS.items()}
    counts = {k: int(v) for k, v in raw.items()}
    left = n - sum(counts.values())
    for k in sorted(raw, key=lambda k: raw[k] - counts[k], reverse=True)[:left]:
        counts[k] += 1
    out = [k for k, c in counts.items() for _ in range(c)]
    rng.shuffle(out)
    return out


def days(d: date, n: int) -> date:
    return d + timedelta(days=n)


# ---------------------------------------------------------------------------
# Planning the timeline of one project
# ---------------------------------------------------------------------------


def plan_project(c: Context, scenario: str) -> dict:
    rng, A = c.rng, c.cfg.as_of
    category = SCENARIOS[scenario][0]
    p: dict = {
        'scenario': scenario,
        'category': category,
        'T': None,  # first day health is worse than Healthy because of the cause
        'D': None,  # first day sentiment starts to decline
        'R': None,  # day the cause is resolved
        'B': None,  # budget breach date
        'causes': [],
        'kind': 'flat',  # flat | lead | lag
        'base': rng.uniform(0.2, 0.5),
        'noise': 0.2,
        'completion': None,
        'comment_end': A,
    }

    if category == IN_PROGRESS:
        S = days(A, -rng.randint(130, 420))
        E = days(A, rng.randint(45, 240))
        if scenario == 'at_risk_schedule':
            S = days(A, -rng.randint(200, 420))
            E = days(A, -rng.randint(5, 70))
        p.update(S=S, E=E)

        if scenario == 'early_warning_attention':
            p['T'] = days(A, -rng.randint(12, 110))
        elif scenario == 'late_surprise_attention':
            p['T'] = days(A, -rng.randint(8, 60))
        elif scenario == 'recovering':
            p['T'] = days(A, -rng.randint(70, 150))
        elif scenario == 'upcoming_attention':
            p['T'] = days(A, rng.randint(7, 30))
        elif scenario == 'at_risk_budget':
            p['B'] = days(A, -rng.randint(15, 90))
            p['T'] = p['B']
        elif scenario == 'at_risk_schedule':
            p['T'] = days(E, 1)
        if p['T'] is not None and scenario not in ('at_risk_budget', 'at_risk_schedule'):
            p['T'] = max(p['T'], days(S, 45))

        if scenario in ('early_warning_attention', 'recovering', 'at_risk_budget', 'at_risk_schedule'):
            p['kind'] = 'lead'
            lead = rng.randint(14, 35)
            p['D'] = days(p['T'], -lead)
        elif scenario == 'upcoming_attention':
            p['kind'] = 'lead'
            lead = rng.randint(max(14, (p['T'] - A).days + 4), 38)
            p['D'] = days(p['T'], -lead)
        elif scenario == 'late_surprise_attention':
            p['kind'] = 'lag'
        elif scenario == 'noisy_negative_healthy':
            p['base'] = rng.uniform(-0.35, -0.15)
            p['noise'] = 0.28
        if scenario == 'recovering':
            p['R'] = days(p['T'], rng.randint(20, 45))

        if scenario in ('early_warning_attention', 'late_surprise_attention', 'recovering'):
            p['causes'] = pick_causes(rng, allow_action=True)
        elif scenario == 'upcoming_attention':
            p['causes'] = pick_causes(rng, allow_action=False)
        elif scenario == 'at_risk_budget':
            p['causes'] = ['budget']
        elif scenario == 'at_risk_schedule':
            p['causes'] = ['schedule']

    elif category == COMPLETED:
        S = days(A, -rng.randint(220, 620))
        C = min(days(A, -15), days(S, rng.randint(130, 380)))
        E = days(C, rng.randint(0, 40))
        p.update(S=S, E=E, completion=C, comment_end=C)
        if scenario == 'completed_early_resolved':
            p['T'] = days(S, rng.randint(50, max(51, (C - S).days - 45)))
            p['kind'] = 'lead'
            p['D'] = days(p['T'], -rng.randint(14, 35))
            p['R'] = days(p['T'], rng.randint(15, 35))
            p['causes'] = pick_causes(rng, allow_action=True)
        elif scenario == 'completed_late_resolved':
            p['T'] = days(C, -rng.randint(30, 60))
            p['kind'] = 'lag'
            p['R'] = days(p['T'], rng.randint(10, 25))
            p['causes'] = pick_causes(rng, allow_action=True)
        elif scenario == 'completed_noisy':
            p['base'] = rng.uniform(-0.35, -0.15)
            p['noise'] = 0.28

    elif category in (ON_HOLD, CANCELLED):
        S = days(A, -rng.randint(100, 400))
        E = days(A, rng.randint(30, 200))
        stop = days(A, -rng.randint(10, 100))
        p.update(S=S, E=E, comment_end=stop, base=rng.uniform(-0.45, -0.15), noise=0.25)

    else:  # NOT_STARTED
        S = days(A, rng.randint(10, 200))
        p.update(S=S, E=days(S, rng.randint(120, 300)), comment_end=None)

    return p


def pick_causes(rng, allow_action: bool) -> list[str]:
    types = ['milestone', 'deliverable'] + (['action', 'approval'] if allow_action else [])
    weights = [0.3, 0.3, 0.2, 0.2][: len(types)]
    first = rng.choices(types, weights)[0]
    causes = [first]
    if rng.random() < 0.3:
        rest = [t for t in types if t != first]
        causes.append(rng.choice(rest))
    return causes


def sentiment_mean(p: dict, t: date) -> float:
    base, low = p['base'], p['low']
    kind, D, T, R = p['kind'], p['D'], p['T'], p['R']
    if kind == 'flat' or T is None:
        return base

    def recover(level: float) -> float:
        if R is None or t < R:
            return level
        frac = clamp((t - R).days / 30, 0, 1)
        return level + (base - level) * frac

    if kind == 'lead':
        if t < D:
            return base
        if t < T:
            frac = (t - D).days / max((T - D).days, 1)
            return base + (low - base) * frac
        return recover(low)
    # lag: sentiment only moves after the event
    if t < T:
        return base
    frac = clamp((t - T).days / 7, 0, 1)
    return recover(base + (low - base) * frac)


# ---------------------------------------------------------------------------
# Building the rows
# ---------------------------------------------------------------------------


def build_projects(c: Context) -> None:
    rng, ds, cfg = c.rng, c.ds, c.cfg
    A = cfg.as_of
    scenarios = scenario_list(cfg.n_projects, rng)
    names = vocab.PROJECT_NAMES[:]
    rng.shuffle(names)
    all_initiatives = [i for rows in c.initiatives_by_year.values() for i in rows]

    for index, scenario in enumerate(scenarios):
        p = plan_project(c, scenario)
        p['low'] = LOW_SENTIMENT + rng.uniform(-0.1, 0.1)
        p['base'] = clamp(p['base'] + (rng.uniform(-0.05, 0.05)), -0.9, 0.9)
        S, E = p['S'], p['E']
        category = p['category']

        title = names[index % len(names)]
        if index >= len(names):
            title = f'{title} Phase {index // len(names) + 1}'
        unit = c.pick_unit(0.3)
        status = rng.choice(vocab.PROJECT_STATUS_BY_CATEGORY[category])

        total = float(round(rng.uniform(2e5, 6e6), -3))
        approved = round(total * rng.uniform(0.7, 1.0), 2)
        if scenario == 'at_risk_budget':
            approved = round(total * rng.uniform(1.05, 1.25), 2)

        if category == COMPLETED:
            progress = 100
        elif category == NOT_STARTED:
            progress = 0
        else:
            elapsed = clamp((A - S).days / max((E - S).days, 1), 0, 1)
            progress = int(clamp(elapsed * 100 * rng.uniform(0.7, 1.05), 3, 95))
        cost = round(approved * progress / 100 * rng.uniform(0.85, 1.1), 2)
        forecast = round(cost / max(progress, 5) * 100, 2)

        project = ds.add(
            'project',
            title=title,
            code=f'PRJ-{index + 1:04d}',
            description=f'{title}: delivery programme run by {unit["name"]}.',
            status=status,
            statusCategory=category,
            priority=rng.choice(['Critical', 'High', 'High', 'Medium', 'Medium', 'Low']),
            type=rng.choice(vocab.PROJECT_TYPES),
            orgUnitId=unit['id'],
            orgUnitName=unit['name'],
            currencyIsoCode='INR',
            totalBudget=total,
            approvedBudget=approved,
            actualCostToDate=cost,
            forecastAtCompletion=forecast,
            health=None,
            overallRiskLevel=None,
            startDate=dt(S),
            endDate=dt(E),
            actualEndDate=dt(p['completion']),
            revisedEndDate=None,
            progress=progress,
            **audit(days(S, -20)),
        )
        history = ProjectHistory(
            project=project,
            budget_breach_date=p['B'],
            board_active=rng.randint(1, 3),
            completion_date=p['completion'],
        )
        ds.histories[project['id']] = history

        build_items(c, project, history, p)
        if 'action' in p['causes']:
            history.overdue_actions_from = p['T']
            history.overdue_actions_until = p['R']

        # Initiatives (a few projects are not linked to any)
        if all_initiatives and rng.random() > 0.05:
            for ini in rng.sample(all_initiatives, rng.randint(1, 2)):
                ds.link(
                    'project_initiatives_initiative',
                    projectId=project['id'],
                    initiativeId=ini['id'],
                )

        c.assign(
            'Project', project, unit['id'], cfg.unassigned_project,
            project_roles=True, created=S,
        )

        # Health as of today, computed from the rows.
        result = health_at(history, A)
        project['health'] = result.health
        project['overallRiskLevel'] = {
            AT_RISK: 'High',
            NEEDS_ATTENTION: 'Medium',
            HEALTHY: 'Low',
        }.get(result.health)

        expected = EXPECTED_HEALTH[scenario]
        if result.health != expected:
            raise AssertionError(
                f'project {project["id"]} ({scenario}): expected {expected}, got {result.health}'
            )

        build_stat(c, project, history, p)
        if category in (IN_PROGRESS, COMPLETED):
            record_timeline(c, project, history, p)
        build_project_comments(c, project, history, p)
        record_scenario(c, project, history, p, result.health)


def build_items(c: Context, project: dict, h: ProjectHistory, p: dict) -> None:
    """Milestones, deliverables and approvals."""
    rng, ds, A = c.rng, c.ds, c.cfg.as_of
    S, E, T, R = p['S'], p['E'], p['T'], p['R']
    category = p['category']
    if category == COMPLETED:
        last = days(p['completion'], -3)
        horizon = p['completion']
    else:
        last = days(E, -5 if p['scenario'] == 'at_risk_schedule' else -10)
        horizon = A
    last = max(last, days(S, 60))

    titles = vocab.MILESTONE_TITLES[:]
    rng.shuffle(titles)
    ms_titles = iter(titles)

    def regular_due(k: int, n: int) -> date:
        span = (last - S).days
        d = days(S, 20 + int((span - 20) * (k + 1) / (n + 1)) + rng.randint(-5, 5))
        return clamp_date(d, days(S, 15), last)

    def clamp_date(d: date, lo: date, hi: date) -> date:
        return max(lo, min(hi, d))

    milestones: list[dict] = []
    n_ms = rng.randint(3, 6)
    for k in range(n_ms):
        due = regular_due(k, n_ms)
        achieved = None
        if category in (IN_PROGRESS, COMPLETED) and due <= horizon:
            achieved = max(S, days(due, -rng.randint(0, 4)))
        elif category in (ON_HOLD, CANCELLED) and due <= p['comment_end'] and rng.random() < 0.6:
            achieved = days(due, -rng.randint(0, 4))
        milestones.append(make_milestone(c, project, next(ms_titles), S, due, achieved, A))

    deliverables: list[dict] = []
    n_del = rng.randint(4, 9)
    d_titles = vocab.DELIVERABLE_TITLES[:]
    rng.shuffle(d_titles)
    for k in range(n_del):
        due = regular_due(k, n_del)
        finished = None
        if category in (IN_PROGRESS, COMPLETED) and due <= horizon:
            finished = days(due, -rng.randint(0, 4))
        elif category in (ON_HOLD, CANCELLED) and due <= p['comment_end'] and rng.random() < 0.5:
            finished = days(due, -rng.randint(0, 4))
        ms = rng.choice(milestones) if milestones and rng.random() < 0.7 else None
        deliverables.append(
            make_deliverable(c, project, d_titles[k % len(d_titles)], S, due, finished, A, ms)
        )

    # Cause items (planted events)
    for cause in p['causes']:
        offset = 0 if cause == p['causes'][0] else rng.randint(0, 6)
        t_cause = days(T, offset)
        if cause == 'milestone':
            milestones.append(
                make_milestone(c, project, next(ms_titles), S, days(t_cause, -1), R, A, cause=True)
            )
        elif cause == 'deliverable':
            deliverables.append(
                make_deliverable(
                    c, project, rng.choice(vocab.DELIVERABLE_TITLES), S,
                    days(t_cause, -1), R, A, rng.choice(milestones), cause=True,
                )
            )
        elif cause == 'approval':
            h.approvals.append(
                make_approval(c, project, t_cause, R, A)
            )

    # Regular approvals, always decided the day they are raised
    if category in (IN_PROGRESS, COMPLETED, ON_HOLD, CANCELLED):
        end_ok = p['completion'] or p['comment_end'] or A
        for _ in range(rng.randint(1, 3)):
            when = days(S, rng.randint(5, max(6, (min(end_ok, A) - S).days - 1)))
            h.approvals.append(make_approval(c, project, when, when, A, regular=True))

    h.milestones = milestones
    h.deliverables = deliverables


def make_milestone(c, project, title, S, due, achieved, A, cause=False) -> dict:
    rng = c.rng
    if achieved is not None and achieved <= A:
        status, progress = 'Achieved', 100
    elif due < A:
        status, progress = 'Delayed', rng.randint(30, 85)
    elif (due - A).days < 21:
        status, progress = 'In Progress', rng.randint(20, 70)
    else:
        status, progress = 'Upcoming', rng.randint(0, 25)
    return c.ds.add(
        'milestone',
        title=title,
        description=f'{title} for {project["title"]}.',
        startDate=dt(days(due, -rng.randint(20, 50)) if due > S else S),
        endDate=dt(due),
        achievedDate=dt(achieved),
        dueDate=dt(due),
        status=status,
        health=None,
        progress=progress,
        priority=rng.choice(['High', 'Medium', 'Medium', 'Low']),
        projectId=project['id'],
        **audit(S),
    )


def make_deliverable(c, project, title, S, due, finished, A, milestone, cause=False) -> dict:
    rng = c.rng
    if finished is not None and finished <= A:
        status = rng.choice(['Completed', 'Approved'])
    elif cause or due < A:
        status = rng.choice(['In Progress', 'Review', 'Revision Needed'])
    elif (due - A).days < 30:
        status = rng.choice(['In Progress', 'Review'])
    else:
        status = 'To Do'
    row = c.ds.add(
        'deliverable',
        title=title,
        description=f'{title} for {project["title"]}.',
        status=status,
        startDate=dt(max(S, days(due, -rng.randint(14, 45)))),
        endDate=dt(finished if status in ('Completed', 'Approved') else None),
        dueDate=dt(due),
        priority=rng.choice(['High', 'Medium', 'Medium', 'Low']),
        projectId=project['id'],
        milestoneId=milestone['id'] if milestone else None,
        **audit(S),
    )
    c.assign(
        'Deliverable', row, project['orgUnitId'], c.cfg.unassigned_deliverable, created=S
    )
    return row


def make_approval(c, project, created: date, decided, A, regular=False) -> dict:
    rng = c.rng
    if decided is not None and decided <= A:
        status = 'Rejected' if (regular and rng.random() < 0.15) else 'Approved'
    else:
        status = 'Pending'
    requester = rng.choice(c.unit_users.get(project['orgUnitId']) or c.users)
    return c.ds.add(
        'approval',
        title=rng.choice(vocab.APPROVAL_TITLES),
        status=status,
        decidedAt=dt(decided if status != 'Pending' else None),
        projectId=project['id'],
        requestedById=requester['id'],
        **audit(created),
    )


def build_stat(c: Context, project: dict, h: ProjectHistory, p: dict) -> None:
    rng, A = c.rng, c.cfg.as_of
    cat = p['category']
    ms = [m for m in h.milestones if m['createdAt'].date() <= A]
    dl = h.deliverables
    achieved = sum(1 for m in ms if m['achievedDate'] and m['achievedDate'].date() <= A)
    delayed = sum(1 for m in ms if m['status'] == 'Delayed')
    closed_del = sum(1 for d in dl if d['status'] in ('Completed', 'Approved'))
    action_overdue = (
        h.overdue_actions_from is not None
        and A >= h.overdue_actions_from
        and (h.overdue_actions_until is None or A < h.overdue_actions_until)
        and cat == IN_PROGRESS
    )
    overdue = rng.randint(2, 9) if action_overdue else 0
    overall = 0 if cat == NOT_STARTED else rng.randint(25, 140)
    closed = int(overall * project['progress'] / 100)
    open_items = overall - closed
    in_prog = int(open_items * 0.5)
    review = int(open_items * 0.2)
    to_do = open_items - in_prog - review
    c.ds.add(
        'project_stat',
        toDo=to_do,
        inProgress=in_prog,
        review=review,
        closed=closed,
        overall=overall,
        overdue=overdue,
        unassigned=rng.randint(0, 4) if overall else 0,
        noDueDate=rng.randint(0, 3) if overall else 0,
        dueToday=rng.randint(0, 3) if cat == IN_PROGRESS else 0,
        needAttention=overdue,
        progress=project['progress'],
        milestoneOverall=len(ms),
        milestoneAchieved=achieved,
        milestoneDelayed=delayed,
        deliverableOverall=len(dl),
        deliverableClosed=closed_del,
        boardActive=h.board_active,
        projectId=project['id'],
        **audit(A),
    )


def record_timeline(c: Context, project: dict, h: ProjectHistory, p: dict) -> None:
    A = c.cfg.as_of
    end = A if p['completion'] is None else min(A, days(p['completion'], 14))
    t = p['S']
    dates = []
    while t <= end:
        dates.append(t)
        t = days(t, 7)
    if dates[-1] != end:
        dates.append(end)
    for t in dates:
        r = health_at(h, t)
        c.ds.health_timeline.append(
            {
                'projectId': project['id'],
                'date': t.isoformat(),
                'health': r.health or '',
            }
        )


def build_project_comments(c: Context, project: dict, h: ProjectHistory, p: dict) -> None:
    rng, A = c.rng, c.cfg.as_of
    end = p['comment_end']
    if end is None:
        return
    S = p['S']
    start = days(S, 3)
    if end <= start:
        return
    scenario = p['scenario']
    unit_id = project['orgUnitId']
    topic = TOPIC_FOR_CAUSE.get(p['causes'][0]) if p['causes'] else None

    def score(t: date) -> float:
        return clamp(sentiment_mean(p, t) + rng.gauss(0, p['noise']), -1, 1)

    dates: list[date] = []
    span = (end - start).days
    for _ in range(rng.randint(10, 26)):
        dates.append(days(start, rng.randint(0, span)))
    if p['D'] is not None:
        d0 = max(start, p['D'])
        d1 = min(p['T'], A) - timedelta(days=1)
        if d1 > d0:
            for _ in range(rng.randint(4, 7)):
                dates.append(days(d0, rng.randint(0, (d1 - d0).days)))
    if p['R'] is not None and p['R'] < end:
        r1 = min(days(p['R'], 30), end)
        for _ in range(3):
            dates.append(days(p['R'], rng.randint(0, max(0, (r1 - p['R']).days))))
    if p['T'] is not None and p['T'] <= min(A, end):
        stop = min(A, end)
        for _ in range(3):
            dates.append(days(p['T'], rng.randint(0, (stop - p['T']).days)))

    subject = f'"{project["title"]}"'
    for when in sorted(d for d in dates if d <= min(A, end)):
        in_event_window = (
            p['D'] is not None and p['D'] <= when <= (p['R'] or A)
        )
        c.add_comment(
            'Project', project, when, score(when), subject, unit_id,
            project_id=project['id'], scenario=scenario,
            preferred_topic=topic if in_event_window else None,
        )

    # A few comments on milestones and deliverables
    for m in h.milestones:
        due = m['dueDate'].date()
        if due > A or due > end or due <= start:
            continue
        for _ in range(rng.choice([0, 0, 1, 2])):
            when = days(due, -rng.randint(0, 10))
            if start <= when <= end:
                c.add_comment(
                    'Milestone', m, when, score(when),
                    f'the "{m["title"]}" milestone', unit_id,
                    project_id=project['id'], scenario=scenario,
                )
    for d in h.deliverables:
        due = d['dueDate'].date()
        if due > A or due > end or due <= start:
            continue
        for _ in range(rng.choice([0, 0, 1])):
            when = days(due, -rng.randint(0, 10))
            if start <= when <= end:
                c.add_comment(
                    'Deliverable', d, when, score(when),
                    f'the {d["title"].lower()}', unit_id,
                    project_id=project['id'], scenario=scenario,
                )


def record_scenario(c: Context, project: dict, h: ProjectHistory, p: dict, health) -> None:
    A = c.cfg.as_of
    first_bad = None
    if p['category'] in (IN_PROGRESS, COMPLETED):
        t = p['S']
        while t <= A:
            r = health_at(h, t).health
            if r in (NEEDS_ATTENTION, AT_RISK):
                first_bad = t
                break
            t = days(t, 1)
    c.ds.project_scenarios.append(
        {
            'projectId': project['id'],
            'scenario': p['scenario'],
            'statusCategory': p['category'],
            'expectedHealthAsOf': EXPECTED_HEALTH[p['scenario']] or '',
            'computedHealthAsOf': health or '',
            'startDate': p['S'].isoformat(),
            'endDate': p['E'].isoformat(),
            'completionDate': p['completion'].isoformat() if p['completion'] else '',
            'eventDate': p['T'].isoformat() if p['T'] else '',
            'causes': '|'.join(p['causes']),
            'declineStart': p['D'].isoformat() if p['D'] else '',
            'leadDays': (p['T'] - p['D']).days if p['D'] and p['T'] else '',
            'resolvedDate': p['R'].isoformat() if p['R'] else '',
            'budgetBreachDate': p['B'].isoformat() if p['B'] else '',
            'firstNonHealthyDate': first_bad.isoformat() if first_bad else '',
            'eventInFuture': bool(p['T'] and p['T'] > A),
        }
    )
