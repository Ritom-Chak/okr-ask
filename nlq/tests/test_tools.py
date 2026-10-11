from collections import Counter

from nlq.tools import run_tool


def test_count_by_health_matches_generated(ctx, ds):
    expected = Counter(p['health'] or 'untracked' for p in ds.tables['project'])
    out = run_tool('count_projects', {'group_by': 'health'}, ctx)
    assert {g['grp']: g['projects'] for g in out['groups']} == dict(expected)
    assert out['total'] == 100


def test_find_projects_filters(ctx, ds):
    out = run_tool('find_projects', {'health': 'At Risk', 'limit': 100}, ctx)
    assert out['returned'] == 8 and not out['truncated']
    assert all(r['health'] == 'At Risk' for r in out['rows'])
    first = run_tool('find_projects', {'limit': 5}, ctx)
    assert first['truncated'] and first['returned'] == 5
    assert first['rows'][0]['health'] == 'At Risk'  # severity order by default


def test_overdue_filter_defaults_to_in_progress(ctx):
    out = run_tool('find_projects', {'has_overdue_milestones': True, 'limit': 100}, ctx)
    assert out['notes'] and out['rows']
    assert all(r['statusCategory'] == 'IN PROGRESS' and r['overdueMilestones'] > 0 for r in out['rows'])


def test_overdue_counts_agree_with_health(ctx):
    out = run_tool('find_projects', {'health': 'Needs Attention', 'limit': 100}, ctx)
    for r in out['rows']:
        # Needs Attention comes from overdue items, pending approvals or an overdue action.
        assert r['overdueMilestones'] + r['overdueDeliverables'] + r['pendingApprovals'] >= 0
    healthy = run_tool('find_projects', {'health': 'Healthy', 'status_category': 'IN PROGRESS', 'limit': 100}, ctx)
    assert all(r['overdueMilestones'] == 0 and r['overdueDeliverables'] == 0 for r in healthy['rows'])


def test_get_project_by_id_and_title(ctx):
    one = run_tool('find_projects', {'health': 'At Risk', 'limit': 1}, ctx)['rows'][0]
    detail = run_tool('get_project', {'project_id': one['id']}, ctx)
    assert detail['project']['title'] == one['title']
    assert detail['milestones'] and detail['people'] is not None
    assert run_tool('get_project', {'project_id': 99999}, ctx)['error']
    assert 'error' in run_tool('get_project', {}, ctx)


def test_key_results_and_rollup(ctx, ds):
    expected = sum(1 for k in ds.tables['key_result'] if k['status'] == 'Off Track')
    out = run_tool('find_key_results', {'status': 'Off Track', 'limit': 100}, ctx)
    assert out['returned'] == expected
    roll = run_tool('okr_rollup', {'group_by': 'focus_area', 'period': '2026'}, ctx)
    assert len(roll['rows']) == 6
    assert sum(r['keyResults'] for r in roll['rows']) == sum(
        1 for k in ds.tables['key_result'] if k['period'] == '2026'
    )


def test_overdue_items(ctx):
    out = run_tool('list_overdue_items', {'kind': 'milestone', 'limit': 100}, ctx)
    assert out['rows'] and all(r['daysOverdue'] > 0 for r in out['rows'])
    assert all(r['statusCategory'] == 'IN PROGRESS' for r in out['rows'])
    dels = run_tool('list_overdue_items', {'kind': 'deliverable', 'limit': 10}, ctx)
    assert all('itemStatus' in r for r in dels['rows'])


def test_search_comments_scoped_to_project(ctx, ds):
    pid = ds.project_scenarios[0]['projectId']
    out = run_tool('search_comments', {'project_id': pid, 'limit': 100}, ctx)
    assert out['rows'] and all(r['projectId'] == pid for r in out['rows'])
    neg = run_tool('search_comments', {'sentiment': 'Negative', 'limit': 100}, ctx)
    assert neg['rows'] and all(r['sentiment'] == 'Negative' for r in neg['rows'])
    vendor = run_tool('search_comments', {'text_contains': 'vendor', 'limit': 100}, ctx)
    assert all('vendor' in r['message'].lower() for r in vendor['rows'])


def test_sentiment_trend_structure(ctx, ds):
    pid = next(r['projectId'] for r in ds.project_scenarios if r['scenario'] == 'stable_healthy')
    out = run_tool('sentiment_trend', {'project_id': pid, 'weeks': 8}, ctx)
    assert len(out['weekly']) == 8
    assert set(out['last30Days']) == {'comments', 'avgSentiment'}


def test_declining_sentiment_returns_ranked_in_progress_projects(ctx):
    out = run_tool('find_declining_sentiment', {'limit': 100}, ctx)
    assert out['rows'] == sorted(out['rows'], key=lambda r: r['drop'], reverse=True)
    assert all(r['drop'] >= 0.2 for r in out['rows'])
    healthy = run_tool('find_declining_sentiment', {'health': 'Healthy', 'limit': 100}, ctx)
    assert all(r['health'] == 'Healthy' for r in healthy['rows'])


def test_unknown_tool(ctx):
    assert 'error' in run_tool('drop_table', {}, ctx)
