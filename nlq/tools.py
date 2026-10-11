"""Typed, read-only tools that Claude can call.

Every tool takes a plain dict of arguments (validated by the JSON schema Claude
sees) and returns a JSON-serialisable dict. Dates are relative to the
organization's "today" (Settings.as_of), never the real clock.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Callable

from sqlalchemy.engine import Engine

from . import sentiment
from .config import Settings
from .db import day, query, ts

HEALTH_VALUES = ['Healthy', 'Needs Attention', 'At Risk', 'untracked']
STATUS_CATEGORIES = ['NOT STARTED', 'IN PROGRESS', 'ON HOLD', 'COMPLETED', 'CANCELLED']
KR_STATUSES = ['Not Started', 'On Track', 'At Risk', 'Off Track', 'Achieved']


@dataclass
class Ctx:
    engine: Engine
    settings: Settings

    @property
    def as_of(self) -> date:
        return self.settings.as_of


def _limit(args: dict, ctx: Ctx) -> int:
    n = int(args.get('limit') or ctx.settings.default_limit)
    return max(1, min(n, ctx.settings.row_limit))


def _like(value: str) -> str:
    return f'%{value.strip()}%'


# Correlated counts shared by several tools (definitions match the health rules).
OVERDUE_MILESTONES = (
    '(SELECT COUNT(*) FROM milestone m WHERE m.projectId = p.id AND m.deletedAt IS NULL '
    'AND m.dueDate < :as_of AND m.achievedDate IS NULL)'
)
OVERDUE_DELIVERABLES = (
    '(SELECT COUNT(*) FROM deliverable d WHERE d.projectId = p.id AND d.deletedAt IS NULL '
    "AND d.dueDate < :as_of AND d.status NOT IN ('Completed', 'Approved'))"
)
PENDING_APPROVALS = (
    "(SELECT COUNT(*) FROM approval a WHERE a.projectId = p.id AND a.deletedAt IS NULL "
    "AND a.status = 'Pending')"
)
NO_ASSIGNEE = (
    "NOT EXISTS (SELECT 1 FROM assignee s WHERE s.entityName = 'Project' "
    'AND s.entityId = p.id AND s.deletedAt IS NULL)'
)
SEVERITY = (
    "CASE p.health WHEN 'At Risk' THEN 3 WHEN 'Needs Attention' THEN 2 "
    "WHEN 'Healthy' THEN 1 ELSE 0 END"
)

PROJECT_FROM = (
    'FROM project p LEFT JOIN org_unit o ON o.id = p.orgUnitId '
    'LEFT JOIN org_unit par ON par.id = o.parentId WHERE p.deletedAt IS NULL'
)


def _project_filters(args: dict, ctx: Ctx) -> tuple[list[str], dict, list[str]]:
    where: list[str] = []
    params: dict[str, Any] = {'as_of': ts(ctx.as_of)}
    notes: list[str] = []

    health = args.get('health')
    if health == 'untracked':
        where.append('p.health IS NULL')
    elif health:
        where.append('p.health = :health')
        params['health'] = health

    category = args.get('status_category')
    wants_overdue = any(
        args.get(k) for k in ('has_overdue_milestones', 'has_overdue_deliverables')
    )
    if not category and wants_overdue:
        category = 'IN PROGRESS'
        notes.append('Restricted to IN PROGRESS projects because overdue items were requested.')
    if category:
        where.append('p.statusCategory = :category')
        params['category'] = category

    if args.get('org_unit'):
        where.append('(o.name LIKE :org OR par.name LIKE :org)')
        params['org'] = _like(args['org_unit'])
    if args.get('name_contains'):
        where.append('p.title LIKE :name')
        params['name'] = _like(args['name_contains'])
    if args.get('priority'):
        where.append('p.priority = :priority')
        params['priority'] = args['priority']
    if args.get('project_type'):
        where.append('p.type = :ptype')
        params['ptype'] = args['project_type']
    if args.get('has_overdue_milestones'):
        where.append(f'{OVERDUE_MILESTONES} > 0')
    if args.get('has_overdue_deliverables'):
        where.append(f'{OVERDUE_DELIVERABLES} > 0')
    if args.get('has_pending_approvals'):
        where.append(f'{PENDING_APPROVALS} > 0')
    if args.get('unassigned'):
        where.append(NO_ASSIGNEE)
    if args.get('ends_before'):
        where.append('p.endDate < :ends_before')
        params['ends_before'] = args['ends_before'] + ' 00:00:00'
    if args.get('ends_after'):
        where.append('p.endDate > :ends_after')
        params['ends_after'] = args['ends_after'] + ' 00:00:00'
    return where, params, notes


def find_projects(args: dict, ctx: Ctx) -> dict:
    where, params, notes = _project_filters(args, ctx)
    order_col = {
        'end_date': 'p.endDate',
        'progress': 'p.progress',
        'title': 'p.title',
        'health_severity': SEVERITY,
        'total_budget': 'p.totalBudget',
    }[args.get('order_by') or 'health_severity']
    direction = 'ASC' if args.get('direction') == 'asc' else 'DESC'
    sql = (
        'SELECT p.id, p.title, p.code, p.statusCategory, p.status, p.health, p.priority, p.type, '
        'p.progress, p.startDate, p.endDate, p.totalBudget, p.approvedBudget, '
        'o.name AS orgUnit, par.name AS businessFunction, '
        f'{OVERDUE_MILESTONES} AS overdueMilestones, '
        f'{OVERDUE_DELIVERABLES} AS overdueDeliverables, '
        f'{PENDING_APPROVALS} AS pendingApprovals '
        + PROJECT_FROM
        + ''.join(f' AND {w}' for w in where)
        + f' ORDER BY {order_col} {direction}, p.id'
    )
    res = query(ctx.engine, sql, params, _limit(args, ctx))
    for r in res.rows:
        r['startDate'], r['endDate'] = day(r['startDate']), day(r['endDate'])
    out = {'rows': res.rows, 'returned': len(res.rows), 'truncated': res.truncated}
    if res.truncated:
        out['hint'] = 'More rows exist. Use count_projects for totals or add filters.'
    if notes:
        out['notes'] = notes
    return out


def count_projects(args: dict, ctx: Ctx) -> dict:
    where, params, notes = _project_filters(args, ctx)
    group = {
        'health': "COALESCE(p.health, 'untracked')",
        'status_category': 'p.statusCategory',
        'business_function': 'COALESCE(par.name, o.name)',
        'org_unit': 'o.name',
        'priority': 'p.priority',
        'project_type': 'p.type',
    }[args['group_by']]
    sql = (
        f'SELECT {group} AS grp, COUNT(*) AS projects '
        + PROJECT_FROM
        + ''.join(f' AND {w}' for w in where)
        + ' GROUP BY grp ORDER BY projects DESC'
    )
    res = query(ctx.engine, sql, params)
    total = sum(r['projects'] for r in res.rows)
    out = {'group_by': args['group_by'], 'groups': res.rows, 'total': total}
    if notes:
        out['notes'] = notes
    return out


def get_project(args: dict, ctx: Ctx) -> dict:
    params: dict[str, Any] = {'as_of': ts(ctx.as_of)}
    if args.get('project_id'):
        cond, params['pid'] = 'p.id = :pid', int(args['project_id'])
    elif args.get('title'):
        cond, params['t'] = 'p.title LIKE :t', _like(args['title'])
    else:
        return {'error': 'Give project_id or title.'}
    found = query(
        ctx.engine,
        'SELECT p.*, o.name AS orgUnit, par.name AS businessFunction ' + PROJECT_FROM + f' AND {cond}',
        params,
        5,
    )
    if not found.rows:
        return {'error': 'No project matched.'}
    if len(found.rows) > 1:
        return {
            'error': 'Several projects matched; ask which one or call again with project_id.',
            'matches': [{'id': r['id'], 'title': r['title']} for r in found.rows],
        }
    p = found.rows[0]
    pid = p['id']
    mil = query(
        ctx.engine,
        'SELECT id, title, dueDate, achievedDate, status FROM milestone '
        'WHERE projectId = :pid AND deletedAt IS NULL ORDER BY dueDate',
        {'pid': pid},
    ).rows
    dele = query(
        ctx.engine,
        'SELECT id, title, dueDate, endDate AS finishedDate, status FROM deliverable '
        'WHERE projectId = :pid AND deletedAt IS NULL ORDER BY dueDate',
        {'pid': pid},
    ).rows
    appr = query(
        ctx.engine,
        'SELECT id, title, status, createdAt AS requestedAt, decidedAt FROM approval '
        'WHERE projectId = :pid AND deletedAt IS NULL ORDER BY createdAt',
        {'pid': pid},
    ).rows
    people = query(
        ctx.engine,
        'SELECT u.name, s.role FROM assignee s JOIN `user` u ON u.id = s.userId '
        "WHERE s.entityName = 'Project' AND s.entityId = :pid AND s.deletedAt IS NULL",
        {'pid': pid},
    ).rows
    as_of = ts(ctx.as_of)
    for m in mil:
        m['dueDate'], m['achievedDate'] = day(m['dueDate']), day(m['achievedDate'])
        m['overdue'] = bool(m['dueDate'] and m['achievedDate'] is None and m['dueDate'] < as_of[:10])
    for d in dele:
        d['dueDate'], d['finishedDate'] = day(d['dueDate']), day(d['finishedDate'])
        d['overdue'] = bool(
            d['dueDate'] and d['status'] not in ('Completed', 'Approved') and d['dueDate'] < as_of[:10]
        )
    for a in appr:
        a['requestedAt'], a['decidedAt'] = day(a['requestedAt']), day(a['decidedAt'])
    return {
        'project': {
            'id': pid,
            'title': p['title'],
            'code': p['code'],
            'statusCategory': p['statusCategory'],
            'status': p['status'],
            'health': p['health'],
            'priority': p['priority'],
            'type': p['type'],
            'progress': p['progress'],
            'startDate': day(p['startDate']),
            'endDate': day(p['endDate']),
            'orgUnit': p['orgUnit'],
            'businessFunction': p['businessFunction'],
            'totalBudget': float(p['totalBudget'] or 0),
            'approvedBudget': float(p['approvedBudget'] or 0),
            'overBudget': float(p['approvedBudget'] or 0) > float(p['totalBudget'] or 0),
        },
        'people': people,
        'milestones': mil,
        'deliverables': dele,
        'approvals': appr,
    }


def find_key_results(args: dict, ctx: Ctx) -> dict:
    where = ['k.deletedAt IS NULL']
    params: dict[str, Any] = {}
    for key, col in (('period', 'k.period'), ('status', 'k.status')):
        if args.get(key):
            where.append(f'{col} = :{key}')
            params[key] = str(args[key])
    if args.get('org_unit'):
        where.append('(o.name LIKE :org OR par.name LIKE :org)')
        params['org'] = _like(args['org_unit'])
    if args.get('title_contains'):
        where.append('k.title LIKE :title')
        params['title'] = _like(args['title_contains'])
    if args.get('goal_contains'):
        where.append('g.title LIKE :goal')
        params['goal'] = _like(args['goal_contains'])
    if args.get('min_progress') is not None:
        where.append('k.progress >= :minp')
        params['minp'] = args['min_progress']
    if args.get('max_progress') is not None:
        where.append('k.progress <= :maxp')
        params['maxp'] = args['max_progress']
    if args.get('unassigned'):
        where.append(
            "NOT EXISTS (SELECT 1 FROM assignee s WHERE s.entityName = 'KeyResult' "
            'AND s.entityId = k.id AND s.deletedAt IS NULL)'
        )
    sql = (
        'SELECT k.id, k.title, k.status, k.progress, k.baselineValue, k.currentValue, k.targetValue, '
        'k.unitOfMeasure, k.period, k.startDate, k.endDate, k.orgUnitName AS orgUnit, '
        'ob.title AS objective, g.title AS goal, st.title AS strategy, fa.title AS focusArea '
        'FROM key_result k JOIN objective ob ON ob.id = k.objectiveId '
        'JOIN goal g ON g.id = ob.goalId JOIN strategy st ON st.id = g.strategyId '
        'JOIN focus_area fa ON fa.id = st.focusAreaId '
        'LEFT JOIN org_unit o ON o.id = k.orgUnitId LEFT JOIN org_unit par ON par.id = o.parentId '
        'WHERE ' + ' AND '.join(where) + ' ORDER BY k.progress ' + ('DESC' if args.get('direction') == 'desc' else 'ASC') + ', k.id'
    )
    res = query(ctx.engine, sql, params, _limit(args, ctx))
    for r in res.rows:
        r['startDate'], r['endDate'] = day(r['startDate']), day(r['endDate'])
        for f in ('baselineValue', 'currentValue', 'targetValue'):
            r[f] = float(r[f]) if r[f] is not None else None
    return {'rows': res.rows, 'returned': len(res.rows), 'truncated': res.truncated}


def okr_rollup(args: dict, ctx: Ctx) -> dict:
    group = {
        'focus_area': 'fa.title',
        'strategy': 'st.title',
        'goal': 'g.title',
        'objective': 'ob.title',
        'org_unit': 'k.orgUnitName',
    }[args['group_by']]
    where, params = ['k.deletedAt IS NULL'], {}
    if args.get('period'):
        where.append('k.period = :period')
        params['period'] = str(args['period'])
    sql = (
        f'SELECT {group} AS grp, COUNT(*) AS keyResults, ROUND(AVG(k.progress), 1) AS avgProgress, '
        "SUM(CASE WHEN k.status = 'Achieved' THEN 1 ELSE 0 END) AS achieved, "
        "SUM(CASE WHEN k.status = 'On Track' THEN 1 ELSE 0 END) AS onTrack, "
        "SUM(CASE WHEN k.status = 'At Risk' THEN 1 ELSE 0 END) AS atRisk, "
        "SUM(CASE WHEN k.status = 'Off Track' THEN 1 ELSE 0 END) AS offTrack, "
        "SUM(CASE WHEN k.status = 'Not Started' THEN 1 ELSE 0 END) AS notStarted "
        'FROM key_result k JOIN objective ob ON ob.id = k.objectiveId '
        'JOIN goal g ON g.id = ob.goalId JOIN strategy st ON st.id = g.strategyId '
        'JOIN focus_area fa ON fa.id = st.focusAreaId WHERE '
        + ' AND '.join(where)
        + f' GROUP BY grp ORDER BY avgProgress {"ASC" if args.get("order") != "desc" else "DESC"}'
    )
    res = query(ctx.engine, sql, params, _limit(args, ctx))
    for r in res.rows:
        r['avgProgress'] = float(r['avgProgress'])
    return {'group_by': args['group_by'], 'rows': res.rows, 'truncated': res.truncated}


def list_overdue_items(args: dict, ctx: Ctx) -> dict:
    params: dict[str, Any] = {'as_of': ts(ctx.as_of)}
    extra = ''
    if args.get('project_id'):
        extra += ' AND p.id = :pid'
        params['pid'] = int(args['project_id'])
    if args.get('org_unit'):
        extra += ' AND (o.name LIKE :org OR par.name LIKE :org)'
        params['org'] = _like(args['org_unit'])
    kind = args.get('kind', 'milestone')
    if kind == 'milestone':
        cond = 'i.achievedDate IS NULL'
        table, extra_cols = 'milestone', ''
    else:
        cond = "i.status NOT IN ('Completed', 'Approved')"
        table, extra_cols = 'deliverable', ', i.status AS itemStatus'
    sql = (
        f'SELECT i.id, i.title, i.dueDate{extra_cols}, p.id AS projectId, p.title AS project, '
        'p.statusCategory, p.health, o.name AS orgUnit '
        f'FROM {table} i JOIN project p ON p.id = i.projectId '
        'LEFT JOIN org_unit o ON o.id = p.orgUnitId LEFT JOIN org_unit par ON par.id = o.parentId '
        f'WHERE i.deletedAt IS NULL AND p.deletedAt IS NULL AND i.dueDate < :as_of AND {cond}'
        f'{extra} AND p.statusCategory = :cat ORDER BY i.dueDate, i.id'
    )
    params['cat'] = args.get('status_category') or 'IN PROGRESS'
    res = query(ctx.engine, sql, params, _limit(args, ctx))
    for r in res.rows:
        r['dueDate'] = day(r['dueDate'])
        r['daysOverdue'] = (ctx.as_of - date.fromisoformat(r['dueDate'])).days
    return {
        'kind': kind,
        'rows': res.rows,
        'returned': len(res.rows),
        'truncated': res.truncated,
        'notes': [f"Only projects with status category {params['cat']}."],
    }


# --- comments and sentiment -------------------------------------------------

SCOPED_COMMENTS = (
    'SELECT c.id AS commentId, c.message, c.createdAt, c.name AS author, c.entityName, c.entityId, '
    "p.id AS projectId FROM comment c JOIN project p ON c.entityName = 'Project' AND c.entityId = p.id "
    'WHERE c.deletedAt IS NULL '
    'UNION ALL '
    'SELECT c.id, c.message, c.createdAt, c.name, c.entityName, c.entityId, m.projectId '
    "FROM comment c JOIN milestone m ON c.entityName = 'Milestone' AND c.entityId = m.id "
    'WHERE c.deletedAt IS NULL '
    'UNION ALL '
    'SELECT c.id, c.message, c.createdAt, c.name, c.entityName, c.entityId, d.projectId '
    "FROM comment c JOIN deliverable d ON c.entityName = 'Deliverable' AND c.entityId = d.id "
    'WHERE c.deletedAt IS NULL'
)


def search_comments(args: dict, ctx: Ctx) -> dict:
    where, params = ['1 = 1'], {}
    if args.get('project_id'):
        where.append('s.projectId = :pid')
        params['pid'] = int(args['project_id'])
    if args.get('text_contains'):
        where.append('s.message LIKE :txt')
        params['txt'] = _like(args['text_contains'])
    if args.get('since'):
        where.append('s.createdAt >= :since')
        params['since'] = args['since'] + ' 00:00:00'
    if args.get('until'):
        where.append('s.createdAt <= :until')
        params['until'] = args['until'] + ' 23:59:59'
    if args.get('last_days'):
        where.append('s.createdAt >= :since2')
        params['since2'] = ts(ctx.as_of - timedelta(days=int(args['last_days'])))
    sql = (
        'SELECT s.*, p.title AS project, p.health FROM (' + SCOPED_COMMENTS + ') s '
        'JOIN project p ON p.id = s.projectId WHERE ' + ' AND '.join(where) + ' ORDER BY s.createdAt DESC'
    )
    res = query(ctx.engine, sql, params)
    want = args.get('sentiment')
    rows = []
    for r in res.rows:
        sc = sentiment.score(r['message'])
        lab = sentiment.label(sc)
        if want and lab != want:
            continue
        rows.append(
            {
                'commentId': r['commentId'],
                'date': day(r['createdAt']),
                'author': r['author'],
                'on': f"{r['entityName']} {r['entityId']}",
                'projectId': r['projectId'],
                'project': r['project'],
                'projectHealth': r['health'],
                'message': r['message'],
                'sentimentScore': sc,
                'sentiment': lab,
            }
        )
    limit = _limit(args, ctx)
    return {'rows': rows[:limit], 'matched': len(rows), 'truncated': len(rows) > limit}


def _project_comment_scores(ctx: Ctx, since: date, project_id: int | None = None) -> dict[int, list[tuple[date, float]]]:
    params: dict[str, Any] = {'since': ts(since), 'until': ts(ctx.as_of + timedelta(days=1))}
    cond = 's.createdAt >= :since AND s.createdAt < :until'
    if project_id:
        cond += ' AND s.projectId = :pid'
        params['pid'] = project_id
    res = query(
        ctx.engine,
        f'SELECT s.projectId, s.createdAt, s.message FROM ({SCOPED_COMMENTS}) s WHERE {cond}',
        params,
    )
    out: dict[int, list[tuple[date, float]]] = defaultdict(list)
    for r in res.rows:
        out[r['projectId']].append(
            (date.fromisoformat(day(r['createdAt'])), sentiment.score(r['message']))
        )
    return out


def _avg(xs: list[float]) -> float | None:
    return round(sum(xs) / len(xs), 3) if xs else None


def sentiment_trend(args: dict, ctx: Ctx) -> dict:
    pid = int(args['project_id'])
    weeks = max(2, min(int(args.get('weeks') or 12), 52))
    since = ctx.as_of - timedelta(days=7 * weeks)
    scores = _project_comment_scores(ctx, since, pid).get(pid, [])
    buckets: dict[int, list[float]] = defaultdict(list)
    for d, s in scores:
        buckets[(ctx.as_of - d).days // 7].append(s)
    series = []
    for w in range(weeks - 1, -1, -1):
        start = ctx.as_of - timedelta(days=7 * (w + 1) - 1)
        series.append(
            {
                'weekStarting': start.isoformat(),
                'comments': len(buckets[w]),
                'avgSentiment': _avg(buckets[w]),
            }
        )
    recent = [s for d, s in scores if (ctx.as_of - d).days < 30]
    prior = [s for d, s in scores if 30 <= (ctx.as_of - d).days < 60]
    return {
        'projectId': pid,
        'weekly': series,
        'last30Days': {'comments': len(recent), 'avgSentiment': _avg(recent)},
        'previous30Days': {'comments': len(prior), 'avgSentiment': _avg(prior)},
        'note': 'Sentiment scores come from a lexicon placeholder model, scale -1 to 1.',
    }


def find_declining_sentiment(args: dict, ctx: Ctx) -> dict:
    window = max(7, min(int(args.get('window_days') or 30), 90))
    min_drop = float(args.get('min_drop') or 0.2)
    min_comments = int(args.get('min_comments') or 3)
    scores = _project_comment_scores(ctx, ctx.as_of - timedelta(days=2 * window))

    params: dict[str, Any] = {}
    where = ["p.deletedAt IS NULL", "p.statusCategory = :cat"]
    params['cat'] = args.get('status_category') or 'IN PROGRESS'
    if args.get('health'):
        if args['health'] == 'untracked':
            where.append('p.health IS NULL')
        else:
            where.append('p.health = :health')
            params['health'] = args['health']
    projects = {
        r['id']: r
        for r in query(
            ctx.engine,
            'SELECT p.id, p.title, p.health, p.statusCategory, p.progress, p.endDate, o.name AS orgUnit '
            'FROM project p LEFT JOIN org_unit o ON o.id = p.orgUnitId WHERE ' + ' AND '.join(where),
            params,
        ).rows
    }
    rows = []
    for pid, items in scores.items():
        if pid not in projects:
            continue
        recent = [s for d, s in items if (ctx.as_of - d).days < window]
        prior = [s for d, s in items if window <= (ctx.as_of - d).days < 2 * window]
        if len(recent) < min_comments or len(prior) < min_comments:
            continue
        drop = round(_avg(prior) - _avg(recent), 3)
        if drop >= min_drop:
            p = projects[pid]
            rows.append(
                {
                    'projectId': pid,
                    'title': p['title'],
                    'health': p['health'],
                    'orgUnit': p['orgUnit'],
                    'recentAvgSentiment': _avg(recent),
                    'priorAvgSentiment': _avg(prior),
                    'drop': drop,
                    'recentComments': len(recent),
                    'priorComments': len(prior),
                }
            )
    rows.sort(key=lambda r: r['drop'], reverse=True)
    limit = _limit(args, ctx)
    return {
        'windowDays': window,
        'minDrop': min_drop,
        'rows': rows[:limit],
        'matched': len(rows),
        'truncated': len(rows) > limit,
        'note': 'Sentiment scores come from a lexicon placeholder model, scale -1 to 1.',
    }


# ---------------------------------------------------------------------------
# Tool registry (schemas Claude sees)
# ---------------------------------------------------------------------------

_PROJECT_FILTER_PROPS = {
    'health': {
        'type': 'string',
        'enum': HEALTH_VALUES,
        'description': 'Computed project health. "untracked" means no health (not started, on hold, cancelled).',
    },
    'status_category': {'type': 'string', 'enum': STATUS_CATEGORIES},
    'org_unit': {
        'type': 'string',
        'description': 'Part of an org unit or business function name. Matches the unit or its parent function.',
    },
    'name_contains': {'type': 'string', 'description': 'Part of the project title.'},
    'priority': {'type': 'string', 'enum': ['Critical', 'High', 'Medium', 'Low']},
    'project_type': {
        'type': 'string',
        'enum': ['Internal', 'External', 'Capital', 'BAU', 'Maintenance', 'Implementation',
                 'Research and Development', 'Regulatory', 'Migration'],
    },
    'has_overdue_milestones': {'type': 'boolean'},
    'has_overdue_deliverables': {'type': 'boolean'},
    'has_pending_approvals': {'type': 'boolean'},
    'unassigned': {'type': 'boolean', 'description': 'Only projects with no assignee.'},
    'ends_before': {'type': 'string', 'description': 'YYYY-MM-DD'},
    'ends_after': {'type': 'string', 'description': 'YYYY-MM-DD'},
}


def _schema(props: dict, required: list[str] | None = None) -> dict:
    return {'type': 'object', 'properties': props, 'required': required or []}


TOOLS: dict[str, tuple[dict, Callable[[dict, Ctx], dict]]] = {
    'find_projects': (
        {
            'name': 'find_projects',
            'description': (
                'List projects matching filters, with health, status, progress, dates, budget and counts of '
                'overdue milestones, overdue deliverables and pending approvals. Use for questions like '
                '"which projects are At Risk" or "projects in Finance with overdue milestones". '
                'Results are capped; use count_projects for totals.'
            ),
            'input_schema': _schema(
                {
                    **_PROJECT_FILTER_PROPS,
                    'order_by': {
                        'type': 'string',
                        'enum': ['health_severity', 'end_date', 'progress', 'title', 'total_budget'],
                    },
                    'direction': {'type': 'string', 'enum': ['asc', 'desc']},
                    'limit': {'type': 'integer', 'minimum': 1, 'maximum': 100},
                }
            ),
        },
        find_projects,
    ),
    'count_projects': (
        {
            'name': 'count_projects',
            'description': (
                'Count projects grouped by a field, with the same filters as find_projects. '
                'Use for "how many" and "breakdown by" questions.'
            ),
            'input_schema': _schema(
                {
                    'group_by': {
                        'type': 'string',
                        'enum': ['health', 'status_category', 'business_function', 'org_unit',
                                 'priority', 'project_type'],
                    },
                    **_PROJECT_FILTER_PROPS,
                },
                ['group_by'],
            ),
        },
        count_projects,
    ),
    'get_project': (
        {
            'name': 'get_project',
            'description': (
                'Full detail of one project: status, health, budget, people, every milestone, deliverable '
                'and approval with overdue flags. Use to explain why a project has its health.'
            ),
            'input_schema': _schema(
                {
                    'project_id': {'type': 'integer'},
                    'title': {'type': 'string', 'description': 'Part of the title, if the id is unknown.'},
                }
            ),
        },
        get_project,
    ),
    'find_key_results': (
        {
            'name': 'find_key_results',
            'description': (
                'List key results with status, progress, targets and their objective, goal, strategy and '
                'focus area. Filter by year (period), status, org unit, progress range or missing owner.'
            ),
            'input_schema': _schema(
                {
                    'period': {'type': 'string', 'description': 'Year, e.g. "2026".'},
                    'status': {'type': 'string', 'enum': KR_STATUSES},
                    'org_unit': {'type': 'string'},
                    'title_contains': {'type': 'string'},
                    'goal_contains': {'type': 'string'},
                    'min_progress': {'type': 'number'},
                    'max_progress': {'type': 'number'},
                    'unassigned': {'type': 'boolean'},
                    'direction': {'type': 'string', 'enum': ['asc', 'desc'], 'description': 'Sort by progress.'},
                    'limit': {'type': 'integer', 'minimum': 1, 'maximum': 100},
                }
            ),
        },
        find_key_results,
    ),
    'okr_rollup': (
        {
            'name': 'okr_rollup',
            'description': (
                'Roll key results up the OKR hierarchy: average progress and status counts grouped by focus '
                'area, strategy, goal, objective or org unit. Use for "how is X doing" questions across levels.'
            ),
            'input_schema': _schema(
                {
                    'group_by': {
                        'type': 'string',
                        'enum': ['focus_area', 'strategy', 'goal', 'objective', 'org_unit'],
                    },
                    'period': {'type': 'string', 'description': 'Year, e.g. "2026".'},
                    'order': {'type': 'string', 'enum': ['asc', 'desc'], 'description': 'By average progress.'},
                    'limit': {'type': 'integer', 'minimum': 1, 'maximum': 100},
                },
                ['group_by'],
            ),
        },
        okr_rollup,
    ),
    'list_overdue_items': (
        {
            'name': 'list_overdue_items',
            'description': (
                'List overdue milestones or deliverables (past due date and not done) with days overdue and '
                'their project. Defaults to IN PROGRESS projects.'
            ),
            'input_schema': _schema(
                {
                    'kind': {'type': 'string', 'enum': ['milestone', 'deliverable']},
                    'project_id': {'type': 'integer'},
                    'org_unit': {'type': 'string'},
                    'status_category': {'type': 'string', 'enum': STATUS_CATEGORIES},
                    'limit': {'type': 'integer', 'minimum': 1, 'maximum': 100},
                },
                ['kind'],
            ),
        },
        list_overdue_items,
    ),
    'search_comments': (
        {
            'name': 'search_comments',
            'description': (
                'Search project comments (including comments on the project milestones and deliverables). '
                'Filter by project, text, date range, last N days or sentiment label. Each comment has a '
                'sentiment score and label. Use for "what are people saying about" questions.'
            ),
            'input_schema': _schema(
                {
                    'project_id': {'type': 'integer'},
                    'text_contains': {'type': 'string', 'description': 'e.g. "vendor", "budget".'},
                    'since': {'type': 'string', 'description': 'YYYY-MM-DD'},
                    'until': {'type': 'string', 'description': 'YYYY-MM-DD'},
                    'last_days': {'type': 'integer', 'description': 'Only the last N days up to today.'},
                    'sentiment': {'type': 'string', 'enum': ['Negative', 'Neutral', 'Positive']},
                    'limit': {'type': 'integer', 'minimum': 1, 'maximum': 100},
                }
            ),
        },
        search_comments,
    ),
    'sentiment_trend': (
        {
            'name': 'sentiment_trend',
            'description': (
                'Weekly average comment sentiment for one project, plus last 30 days versus the previous 30.'
            ),
            'input_schema': _schema(
                {
                    'project_id': {'type': 'integer'},
                    'weeks': {'type': 'integer', 'minimum': 2, 'maximum': 52},
                },
                ['project_id'],
            ),
        },
        sentiment_trend,
    ),
    'find_declining_sentiment': (
        {
            'name': 'find_declining_sentiment',
            'description': (
                'Early-warning search: projects whose comment sentiment fell between the previous window and '
                'the latest window. Combine with health="Healthy" to find projects that look fine on paper '
                'but whose comments are turning negative. Defaults to IN PROGRESS projects.'
            ),
            'input_schema': _schema(
                {
                    'window_days': {'type': 'integer', 'minimum': 7, 'maximum': 90},
                    'min_drop': {'type': 'number', 'description': 'Minimum fall in average sentiment. Default 0.2.'},
                    'min_comments': {'type': 'integer', 'description': 'Minimum comments per window. Default 3.'},
                    'health': {'type': 'string', 'enum': HEALTH_VALUES},
                    'status_category': {'type': 'string', 'enum': STATUS_CATEGORIES},
                    'limit': {'type': 'integer', 'minimum': 1, 'maximum': 100},
                }
            ),
        },
        find_declining_sentiment,
    ),
}


def tool_specs() -> list[dict]:
    return [spec for spec, _ in TOOLS.values()]


def run_tool(name: str, args: dict, ctx: Ctx) -> dict:
    if name not in TOOLS:
        return {'error': f'Unknown tool {name}.'}
    return TOOLS[name][1](args or {}, ctx)
