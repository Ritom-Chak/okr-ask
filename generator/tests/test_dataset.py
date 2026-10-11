import re
from collections import Counter
from datetime import date
from pathlib import Path

import pytest

from generator.build import build
from generator.config import GenConfig
from generator.health import AT_RISK, HEALTHY, NEEDS_ATTENTION, health_at
from generator.model import Dataset

ENTITY_DIR = Path(__file__).resolve().parents[2] / 'src' / 'common' / 'entity'
TABLE_FILES = {
    'org_unit': 'org-unit', 'user': 'user', 'focus_area': 'focus-area',
    'strategy': 'strategy', 'goal': 'goal', 'objective': 'objective',
    'key_result': 'key-result', 'initiative': 'initiative', 'project': 'project',
    'project_stat': 'project-stat', 'milestone': 'milestone',
    'deliverable': 'deliverable', 'approval': 'approval', 'comment': 'comment',
    'assignee': 'assignee',
}


@pytest.fixture(scope='module')
def ds() -> Dataset:
    return build(GenConfig())


def props(table: str) -> set[str]:
    text = (ENTITY_DIR / f'{TABLE_FILES[table]}.entity.ts').read_text()
    return set(re.findall(r'^  (\w+)[!?]?: ', text, re.M)) | {
        'id', 'createdAt', 'updatedAt', 'deletedAt'
    }


def test_columns_exist_in_entities(ds):
    for table, file in TABLE_FILES.items():
        rows = ds.tables[table]
        assert rows, table
        unknown = set().union(*(set(r) for r in rows)) - props(table)
        assert not unknown, f'{table}: {unknown}'


def test_foreign_keys_resolve(ds):
    ids = {t: {r['id'] for r in ds.tables[t]} for t in Dataset.LOAD_ORDER if ds.tables[t] and 'id' in ds.tables[t][0]}
    checks = [
        ('user', 'orgUnitId', 'org_unit'), ('strategy', 'focusAreaId', 'focus_area'),
        ('goal', 'strategyId', 'strategy'), ('objective', 'goalId', 'goal'),
        ('key_result', 'objectiveId', 'objective'), ('milestone', 'projectId', 'project'),
        ('deliverable', 'projectId', 'project'), ('approval', 'projectId', 'project'),
        ('project_stat', 'projectId', 'project'), ('comment', 'userId', 'user'),
        ('assignee', 'userId', 'user'), ('approval', 'requestedById', 'user'),
    ]
    for table, col, parent in checks:
        for r in ds.tables[table]:
            assert r[col] in ids[parent], (table, col, r[col])
    for r in ds.tables['deliverable']:
        if r['milestoneId'] is not None:
            assert r['milestoneId'] in ids['milestone']


def test_polymorphic_links_resolve(ds):
    table_of = {'Project': 'project', 'Milestone': 'milestone', 'Deliverable': 'deliverable',
                'KeyResult': 'key_result', 'Initiative': 'initiative', 'Goal': 'goal',
                'Objective': 'objective'}
    ids = {n: {r['id'] for r in ds.tables[t]} for n, t in table_of.items()}
    for table in ('comment', 'assignee'):
        for r in ds.tables[table]:
            assert r['entityId'] in ids[r['entityName']]


def test_deterministic_for_same_seed():
    a, b = build(GenConfig(seed=7)), build(GenConfig(seed=7))
    assert a.summary() == b.summary()
    assert [r['message'] for r in a.tables['comment']] == [r['message'] for r in b.tables['comment']]
    assert build(GenConfig(seed=8)).tables['comment'][0] != a.tables['comment'][0]


def test_stored_health_matches_replay(ds):
    A = GenConfig().as_of
    for p in ds.tables['project']:
        assert p['health'] == health_at(ds.histories[p['id']], A).health


def test_scenario_health_mix(ds):
    mix = Counter(r['computedHealthAsOf'] for r in ds.project_scenarios)
    assert mix[HEALTHY] > 0 and mix[NEEDS_ATTENTION] > 0 and mix[AT_RISK] > 0
    for r in ds.project_scenarios:
        assert r['computedHealthAsOf'] == r['expectedHealthAsOf']


def test_first_non_healthy_equals_event_date(ds):
    for r in ds.project_scenarios:
        if r['firstNonHealthyDate']:
            assert r['firstNonHealthyDate'] == r['eventDate'], r


def test_no_unplanned_non_healthy_periods(ds):
    planned = {r['projectId'] for r in ds.project_scenarios if r['eventDate']}
    for row in ds.health_timeline:
        if row['health'] in (NEEDS_ATTENTION, AT_RISK):
            assert row['projectId'] in planned


def test_sentiment_declines_before_event(ds):
    """In early-warning projects, comments in the lead window are lower than the stable period."""
    truth = ds.comment_truth
    diffs = []
    for r in ds.project_scenarios:
        if r['scenario'] != 'early_warning_attention':
            continue
        pid = r['projectId']
        mine = [c for c in truth if c['projectId'] == pid]
        before = [c['intendedScore'] for c in mine if c['createdAt'][:10] < r['declineStart']]
        window = [c['intendedScore'] for c in mine
                  if r['declineStart'] <= c['createdAt'][:10] < r['eventDate']]
        if before and window:
            diffs.append(sum(window) / len(window) - sum(before) / len(before))
    assert diffs and sum(diffs) / len(diffs) < -0.2


def test_late_surprise_has_no_early_decline(ds):
    for r in ds.project_scenarios:
        assert (r['scenario'] != 'late_surprise_attention') or r['declineStart'] == ''


def test_upcoming_events_are_in_future_and_not_yet_visible(ds):
    A = GenConfig().as_of.isoformat()
    ups = [r for r in ds.project_scenarios if r['scenario'] == 'upcoming_attention']
    assert ups
    for r in ups:
        assert r['eventDate'] > A and r['declineStart'] < A and r['firstNonHealthyDate'] == ''


def test_small_config_builds():
    small = build(GenConfig(n_projects=20, n_users=120))
    assert small.count('project') == 20
