"""Builds the whole synthetic organization in memory."""

from __future__ import annotations

import random
from collections import defaultdict
from datetime import date, timedelta

from . import comments as comment_text
from . import vocab
from .config import GenConfig
from .model import Dataset, audit, dt

PERIOD_IDS = {2025: 1, 2026: 2}


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


class Context:
    """Shared state while building."""

    def __init__(self, cfg: GenConfig, rng: random.Random, ds: Dataset) -> None:
        self.cfg = cfg
        self.rng = rng
        self.ds = ds
        self.parents: list[dict] = []
        self.children_of: dict[int, list[dict]] = defaultdict(list)
        self.unit_by_id: dict[int, dict] = {}
        self.users: list[dict] = []
        self.unit_users: dict[int, list[dict]] = defaultdict(list)
        self.user_by_id: dict[int, dict] = {}
        self.assignees_of: dict[tuple[str, int], list[dict]] = {}

    # --- units -------------------------------------------------------------
    def pick_unit(self, parent_prob: float = 0.3) -> dict:
        if self.rng.random() < parent_prob:
            return self.rng.choice(self.parents)
        parent = self.rng.choice(self.parents)
        return self.rng.choice(self.children_of[parent['id']])

    def unit_below(self, unit: dict) -> dict:
        """A child of unit if it is a parent, else the unit itself."""
        if unit['level'] == 0 and self.children_of[unit['id']] and self.rng.random() < 0.7:
            return self.rng.choice(self.children_of[unit['id']])
        return unit

    # --- people ------------------------------------------------------------
    def assign(
        self,
        entity_name: str,
        entity: dict,
        unit_id: int | None,
        unassigned_prob: float = 0.0,
        project_roles: bool = False,
        created: date | None = None,
    ) -> list[dict]:
        """Create assignee rows. Returns the users assigned (empty if unassigned)."""
        rng = self.rng
        key = (entity_name, entity['id'])
        if rng.random() < unassigned_prob:
            self.assignees_of[key] = []
            return []
        pool = self.unit_users.get(unit_id) or self.users
        k = min(len(pool), 1 + rng.randint(0, 3))
        chosen = rng.sample(pool, k)
        created_at = created or entity['createdAt']
        for i, user in enumerate(chosen):
            if i == 0:
                role = 'Owner'
            elif project_roles:
                role = rng.choice(['Member', 'Member', 'Member', 'Stakeholder', 'Sponsor'])
            else:
                role = rng.choice(['Contributor', 'Contributor', 'Stakeholder'])
            self.ds.add(
                'assignee',
                userId=user['id'],
                entityName=entity_name,
                entityId=entity['id'],
                role=role,
                **audit(created_at),
            )
        self.assignees_of[key] = chosen
        return chosen

    def commenter(self, entity_name: str, entity_id: int, unit_id: int | None) -> dict:
        members = self.assignees_of.get((entity_name, entity_id)) or []
        if members and self.rng.random() < 0.85:
            return self.rng.choice(members)
        return self.rng.choice(self.unit_users.get(unit_id) or self.users)

    def add_comment(
        self,
        entity_name: str,
        entity: dict,
        when: date,
        score: float,
        subject: str,
        unit_id: int | None,
        project_id: int | None = None,
        scenario: str | None = None,
        preferred_topic: str | None = None,
    ) -> dict:
        rng = self.rng
        author = self.commenter(entity_name, entity['id'], unit_id)
        dep = rng.choice(vocab.DEPENDENCIES)
        person = rng.choice(self.users)['name'].split()[0]
        text, topic = comment_text.make_comment(
            rng, score, subject, dep, person, preferred_topic
        )
        stamp = dt(when).replace(hour=rng.randint(8, 19), minute=rng.randint(0, 59))
        row = self.ds.add(
            'comment',
            message=text,
            entityName=entity_name,
            entityId=entity['id'],
            name=author['name'],
            email=author['email'],
            userId=author['id'],
            createdAt=stamp,
            updatedAt=stamp,
            deletedAt=None,
        )
        self.ds.comment_truth.append(
            {
                'commentId': row['id'],
                'entityName': entity_name,
                'entityId': entity['id'],
                'projectId': project_id,
                'scenario': scenario or '',
                'topic': topic,
                'intendedScore': round(score, 3),
                'intendedLabel': comment_text.sentiment_label(score),
                'createdAt': stamp.isoformat(),
            }
        )
        return row


# ---------------------------------------------------------------------------
# Organization and users
# ---------------------------------------------------------------------------


def build_org(c: Context) -> None:
    created = date(2024, 1, 1)
    for parent_name, child_names in vocab.ORG_TREE.items():
        parent = c.ds.add(
            'org_unit', name=parent_name, level=0, parentId=None, **audit(created)
        )
        c.parents.append(parent)
        c.unit_by_id[parent['id']] = parent
        for child_name in child_names:
            child = c.ds.add(
                'org_unit',
                name=child_name,
                level=1,
                parentId=parent['id'],
                **audit(created),
            )
            c.children_of[parent['id']].append(child)
            c.unit_by_id[child['id']] = child


def build_users(c: Context) -> None:
    rng = c.rng
    leaf_units = [u for kids in c.children_of.values() for u in kids]
    seen: dict[str, int] = {}
    for _ in range(c.cfg.n_users):
        first = rng.choice(vocab.FIRST_NAMES)
        last = rng.choice(vocab.LAST_NAMES)
        base = f'{first}.{last}'.lower()
        seen[base] = seen.get(base, 0) + 1
        suffix = '' if seen[base] == 1 else str(seen[base])
        email = f'{base}{suffix}@{vocab.EMAIL_DOMAIN}'
        unit = rng.choice(c.parents) if rng.random() < 0.05 else rng.choice(leaf_units)
        user = c.ds.add(
            'user',
            name=f'{first} {last}',
            email=email,
            initials=f'{first[0]}{last[0]}',
            userType='Internal',
            isActive=rng.random() > 0.03,
            orgUnitId=unit['id'],
            orgUnitName=unit['name'],
            **audit(date(2024, 1, 15)),
        )
        c.users.append(user)
        c.user_by_id[user['id']] = user
        c.unit_users[unit['id']].append(user)
        if unit['parentId']:
            c.unit_users[unit['parentId']].append(user)
    # Make sure every unit has someone so assignment never falls back to "anyone".
    for unit_id, unit in c.unit_by_id.items():
        if not c.unit_users[unit_id]:
            c.unit_users[unit_id].append(rng.choice(c.users))


# ---------------------------------------------------------------------------
# Enterprise Performance: focus areas -> strategies -> goals -> objectives -> KRs
# ---------------------------------------------------------------------------


def year_bounds(year: int) -> tuple[date, date]:
    return date(year, 1, 1), date(year, 12, 31)


def fraction_elapsed(start: date, end: date, today: date) -> float:
    if today <= start:
        return 0.0
    if today >= end:
        return 1.0
    return (today - start).days / max((end - start).days, 1)


def kr_status(progress: float, expected: float, started: bool) -> str:
    if progress >= 1.0:
        return 'Achieved'
    if progress <= 0.0 or not started:
        return 'Not Started'
    ratio = progress / max(expected, 0.05)
    if ratio >= 0.9:
        return 'On Track'
    if ratio >= 0.65:
        return 'At Risk'
    return 'Off Track'


def build_ep(c: Context) -> None:
    rng, ds, cfg = c.rng, c.ds, c.cfg
    A = cfg.as_of

    focus_rows = {}
    for name, data in vocab.FOCUS_AREAS.items():
        focus_rows[name] = ds.add(
            'focus_area',
            title=name,
            description=data['description'],
            isActive=True,
            status='Active',
            **audit(date(2024, 1, 1)),
        )

    strategies_by_year: dict[int, list[dict]] = defaultdict(list)
    goals_of: dict[int, list[dict]] = defaultdict(list)
    objectives_of: dict[int, list[dict]] = defaultdict(list)
    krs_of: dict[int, list[dict]] = defaultdict(list)
    kr_all: list[dict] = []
    fa_of_strategy: dict[int, str] = {}

    for year in cfg.years:
        ystart, yend = year_bounds(year)
        for idx, (fa_name, data) in enumerate(vocab.FOCUS_AREAS.items()):
            n_strat = 2 if (year == max(cfg.years) and idx < 4) else 1
            for title in rng.sample(data['strategies'], n_strat):
                strategy = ds.add(
                    'strategy',
                    title=title,
                    description=f'{title} to support the focus area "{fa_name}".',
                    periodId=PERIOD_IDS[year],
                    period=str(year),
                    category=rng.choice(['Growth', 'Efficiency', 'Risk', 'Innovation']),
                    status='Planned',
                    progress=0,
                    health=None,
                    startDate=dt(ystart),
                    endDate=dt(yend),
                    focusAreaId=focus_rows[fa_name]['id'],
                    **audit(ystart - timedelta(days=30)),
                )
                strategies_by_year[year].append(strategy)
                fa_of_strategy[strategy['id']] = fa_name

                goal_titles = rng.sample(data['goals'], rng.randint(2, 3))
                for g_title in goal_titles:
                    unit = c.pick_unit(0.35)
                    goal = ds.add(
                        'goal',
                        title=g_title,
                        description=f'{g_title}, owned by {unit["name"]}.',
                        status='Planned',
                        scope='Business Function' if unit['level'] == 0 else 'Team',
                        orgUnitId=unit['id'],
                        orgUnitName=unit['name'],
                        periodId=PERIOD_IDS[year],
                        period=str(year),
                        privacy='Private' if rng.random() < 0.1 else 'Public',
                        health=None,
                        startDate=dt(ystart),
                        endDate=dt(yend),
                        focusAreaId=focus_rows[fa_name]['id'],
                        strategyId=strategy['id'],
                        **audit(ystart - timedelta(days=20)),
                    )
                    goals_of[strategy['id']].append(goal)
                    c.assign('Goal', goal, unit['id'], created=ystart)

                    for o_title in rng.sample(data['objectives'], rng.randint(2, 3)):
                        o_unit = c.unit_below(unit)
                        objective = ds.add(
                            'objective',
                            title=o_title,
                            description=f'{o_title} within {o_unit["name"]}.',
                            orgUnitId=o_unit['id'],
                            orgUnitName=o_unit['name'],
                            status='Draft',
                            periodId=PERIOD_IDS[year],
                            period=str(year),
                            health=None,
                            startDate=dt(ystart),
                            endDate=dt(yend),
                            goalId=goal['id'],
                            strategyId=strategy['id'],
                            **audit(ystart - timedelta(days=10)),
                        )
                        objectives_of[goal['id']].append(objective)
                        c.assign('Objective', objective, o_unit['id'], 0.03, created=ystart)

                        kr_pool = rng.sample(data['key_results'], rng.randint(2, min(4, len(data['key_results']))))
                        for kr_t in kr_pool:
                            kr = make_key_result(c, kr_t, objective, o_unit, year, A)
                            krs_of[objective['id']].append(kr)
                            kr_all.append(kr)

    # Roll status and progress up the tree.
    for year in cfg.years:
        for strategy in strategies_by_year[year]:
            goal_progress = []
            for goal in goals_of[strategy['id']]:
                obj_progress = []
                for objective in objectives_of[goal['id']]:
                    krs = krs_of[objective['id']]
                    p = sum(k['progress'] for k in krs) / len(krs) / 100
                    obj_progress.append(p)
                    if all(k['status'] == 'Achieved' for k in krs):
                        objective['status'] = 'Achieved'
                    elif p == 0:
                        objective['status'] = rng.choice(['Draft', 'Committed'])
                    elif rng.random() < 0.03:
                        objective['status'] = 'Abandoned'
                    else:
                        objective['status'] = 'In Progress'
                gp = sum(obj_progress) / len(obj_progress)
                goal_progress.append(gp)
                if year < A.year:
                    goal['status'] = 'Achieved' if gp >= 0.85 else 'Not Achieved'
                elif gp == 0:
                    goal['status'] = 'Planned'
                else:
                    goal['status'] = 'In Progress'
            sp = sum(goal_progress) / len(goal_progress)
            strategy['progress'] = round(sp * 100)
            if year < A.year:
                strategy['status'] = 'Retired' if rng.random() < 0.15 else 'Completed'
            else:
                strategy['status'] = 'Active' if sp > 0 else 'Planned'

    build_initiatives(c, strategies_by_year, krs_of, objectives_of, goals_of)
    build_ep_comments(c, kr_all)


def make_key_result(
    c: Context, template: tuple, objective: dict, unit: dict, year: int, A: date
) -> dict:
    rng = c.rng
    title, m_type, unit_of_measure, direction, base_rng, target_rng = template
    ystart, yend = year_bounds(year)

    start = ystart
    end = yend
    if rng.random() < 0.35:
        start = date(year, rng.choice([1, 4, 7]), 1)
        quarter_end = {1: date(year, 3, 31), 4: date(year, 6, 30), 7: date(year, 9, 30)}
        end = rng.choice([quarter_end[start.month], date(year, 9, 30), yend])
        if end <= start:
            end = yend

    expected = fraction_elapsed(start, end, A)
    started = A >= start
    if year < A.year:
        p = clamp(rng.uniform(0.35, 1.15), 0, 1.0)
    elif not started:
        p = 0.0
    else:
        p = clamp(expected * rng.uniform(0.45, 1.25) + rng.uniform(-0.04, 0.04), 0, 1.0)
        if rng.random() < 0.07 and expected >= 0.9:
            p = 1.0

    base = round(rng.uniform(*base_rng), 1 if base_rng[1] < 100 else 0)
    target = round(rng.uniform(*target_rng), 1 if target_rng[1] < 100 else 0)
    current = round(base + (target - base) * p, 2)
    status = kr_status(p, expected, started)

    kr = c.ds.add(
        'key_result',
        title=title,
        description=f'Move from {base} to {target} {unit_of_measure}.',
        orgUnitId=unit['id'],
        orgUnitName=unit['name'],
        status=status,
        periodId=PERIOD_IDS[year],
        period=str(year),
        health=None,
        startDate=dt(start),
        endDate=dt(end),
        measurementType=m_type,
        unitOfMeasure=unit_of_measure,
        baselineValue=base,
        targetValue=target,
        currentValue=current,
        progress=round(p * 100),
        objectiveId=objective['id'],
        **audit(ystart - timedelta(days=5)),
    )
    c.assign(
        'KeyResult',
        kr,
        unit['id'],
        c.cfg.unassigned_key_result,
        created=ystart,
    )
    return kr


def build_initiatives(
    c: Context,
    strategies_by_year: dict[int, list[dict]],
    krs_of: dict[int, list[dict]],
    objectives_of: dict[int, list[dict]],
    goals_of: dict[int, list[dict]],
) -> None:
    rng, ds, cfg = c.rng, c.ds, c.cfg
    A = cfg.as_of
    titles = vocab.INITIATIVE_TITLES[:]
    rng.shuffle(titles)
    plan = {max(cfg.years): 30, min(cfg.years): 12}
    used = 0
    c.initiatives_by_year: dict[int, list[dict]] = defaultdict(list)

    for year in sorted(cfg.years, reverse=True):
        ystart, yend = year_bounds(year)
        strategies = strategies_by_year[year]
        for _ in range(plan.get(year, 10)):
            title = titles[used % len(titles)]
            used += 1
            unit = c.pick_unit(0.3)
            if year < A.year:
                status = rng.choices(
                    ['Completed', 'Cancelled', 'On Hold'], [0.75, 0.1, 0.15]
                )[0]
            else:
                status = rng.choices(
                    ['In Progress', 'Planned', 'On Hold', 'Completed', 'Cancelled'],
                    [0.5, 0.15, 0.1, 0.17, 0.08],
                )[0]
            phase = {
                'Planned': 'Planning',
                'In Progress': rng.choice(['Discovery', 'Execution', 'Rollout']),
                'On Hold': 'Execution',
                'Completed': 'Closure',
                'Cancelled': 'Closure',
            }[status]
            start = ystart + timedelta(days=rng.randint(0, 150))
            end = min(yend, start + timedelta(days=rng.randint(90, 280)))
            initiative = ds.add(
                'initiative',
                title=title if year == max(cfg.years) else f'{title} (Phase 1)',
                description=f'{title}, led by {unit["name"]}.',
                purpose=f'Deliver measurable progress on strategy through {title.lower()}.',
                impact=rng.choice(['High', 'Medium', 'Significant', 'Moderate']),
                priority=rng.choice(['Critical', 'High', 'High', 'Medium', 'Low']),
                status=status,
                domain=rng.choice(vocab.INITIATIVE_DOMAINS),
                periodId=PERIOD_IDS[year],
                period=str(year),
                orgUnitId=unit['id'],
                orgUnitName=unit['name'],
                phase=phase,
                health=None,
                startDate=dt(start),
                endDate=dt(end),
                **audit(start - timedelta(days=15)),
            )
            c.initiatives_by_year[year].append(initiative)
            c.assign('Initiative', initiative, unit['id'], 0.05, created=start)

            linked = rng.sample(strategies, min(len(strategies), rng.randint(1, 2)))
            kr_candidates = []
            for strategy in linked:
                ds.link(
                    'initiative_strategies_strategy',
                    initiativeId=initiative['id'],
                    strategyId=strategy['id'],
                )
                for goal in goals_of[strategy['id']]:
                    for objective in objectives_of[goal['id']]:
                        kr_candidates.extend(krs_of[objective['id']])
            for kr in rng.sample(kr_candidates, min(len(kr_candidates), rng.randint(2, 4))):
                ds.link(
                    'initiative_key_results_key_result',
                    initiativeId=initiative['id'],
                    keyResultId=kr['id'],
                )


def build_ep_comments(c: Context, kr_all: list[dict]) -> None:
    rng, A = c.rng, c.cfg.as_of
    status_mean = {
        'Achieved': 0.7,
        'On Track': 0.45,
        'Not Started': 0.0,
        'At Risk': -0.3,
        'Off Track': -0.6,
    }
    for kr in kr_all:
        start = kr['startDate'].date()
        if start >= A:
            continue
        end = min(A, kr['endDate'].date())
        span = max((end - start).days, 1)
        for _ in range(rng.choices([0, 1, 2, 3, 4], [0.25, 0.3, 0.2, 0.15, 0.1])[0]):
            when = start + timedelta(days=rng.randint(0, span))
            score = clamp(status_mean[kr['status']] + rng.gauss(0, 0.22), -1, 1)
            c.add_comment(
                'KeyResult',
                kr,
                when,
                score,
                f'"{kr["title"].lower()}"',
                kr['orgUnitId'],
                scenario=f'kr_{kr["status"].lower().replace(" ", "_")}',
            )

    init_mean = {
        'Completed': 0.55,
        'In Progress': 0.25,
        'Planned': 0.1,
        'On Hold': -0.35,
        'Cancelled': -0.4,
    }
    for rows in c.initiatives_by_year.values():
        for ini in rows:
            start = ini['startDate'].date()
            if start >= A:
                continue
            end = min(A, ini['endDate'].date())
            span = max((end - start).days, 1)
            for _ in range(rng.randint(0, 3)):
                when = start + timedelta(days=rng.randint(0, span))
                score = clamp(init_mean[ini['status']] + rng.gauss(0, 0.25), -1, 1)
                c.add_comment(
                    'Initiative',
                    ini,
                    when,
                    score,
                    f'the {ini["title"]} initiative',
                    ini['orgUnitId'],
                    scenario=f'initiative_{ini["status"].lower().replace(" ", "_")}',
                )


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def build(cfg: GenConfig | None = None) -> Dataset:
    from .projects import build_projects  # imported here to avoid a cycle

    cfg = cfg or GenConfig()
    rng = random.Random(cfg.seed)
    ds = Dataset()
    c = Context(cfg, rng, ds)
    build_org(c)
    build_users(c)
    build_ep(c)
    build_projects(c)
    return ds
