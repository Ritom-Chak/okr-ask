"""Hardening tests: leakage, dirty data, missing data, determinism, planted-signal recovery, read-only access."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from risk import checks, panel, scoring, study, tone
from risk.db import Frames, parse_dates
from risk.pipeline import Settings, run
from risk.tests.synth import D, StubTone, empty_owner, make_frames

AS_OF = D('2027-03-01')
FEATS = ['elapsed_frac', 'overdue_ms', 'late_recent', 'pend', 'pend_old', 'rejected_8w', 'comment_count_4w']


@pytest.fixture(scope='module')
def sim():
    return tone.simulated_data('default')


def test_no_leakage_from_the_future():
    """Adding events dated after a week must not change that week's signs."""
    base = make_frames(30, seed=1, with_comments=True)
    owner = pd.DataFrame(dict(project_id=base.comments.entityId, createdAt=base.comments.createdAt, tone=0.5))
    before = panel.build_panel(base, owner, AS_OF)
    cutoff = D('2025-08-01')
    more = make_frames(30, seed=1, with_comments=True)
    more.approvals = pd.concat([more.approvals, pd.DataFrame([dict(id=9999, projectId=p, status='Rejected',
                               createdAt=cutoff + pd.Timedelta(days=3), decidedAt=cutoff + pd.Timedelta(days=9)) for p in range(1, 31)])])
    more.milestones = more.milestones.assign(achievedDate=more.milestones.achievedDate.where(more.milestones.dueDate < cutoff,
                                                                                            more.milestones.achievedDate + pd.Timedelta(days=40)))
    owner2 = pd.concat([owner, pd.DataFrame(dict(project_id=range(1, 31), createdAt=cutoff + pd.Timedelta(days=2), tone=-1.0))])
    after = panel.build_panel(more, owner2, AS_OF)
    key = ['project_id', 'week']
    a = before[before.week <= cutoff].set_index(key)[FEATS].sort_index()
    b = after[after.week <= cutoff].set_index(key)[FEATS].sort_index()
    assert len(a) > 0
    pd.testing.assert_frame_equal(a, b, check_dtype=False)


def test_timezone_aware_dates_are_handled():
    fr = make_frames(10, seed=2)
    fr.milestones['dueDate'] = fr.milestones.dueDate.dt.tz_localize('UTC')
    fr.projects['startDate'] = fr.projects.startDate.dt.tz_localize('Asia/Kolkata')
    fr = parse_dates(fr)
    assert fr.milestones.dueDate.dt.tz is None
    assert len(panel.weekly_table(fr, empty_owner(), AS_OF)) > 0


def test_dirty_rows_are_reported_and_do_not_crash():
    fr = make_frames(20, seed=3)
    fr.milestones.loc[0, 'dueDate'] = pd.NaT
    fr.milestones.loc[1, 'projectId'] = 9999
    fr.projects.loc[2, 'endDate'] = fr.projects.loc[2, 'startDate'] - pd.Timedelta(days=5)
    fr.projects = pd.concat([fr.projects, fr.projects.iloc[[0]]])                      # duplicate id
    fr.links = pd.concat([fr.links, fr.links.iloc[[0]], pd.DataFrame(dict(projectId=[777], initiativeId=[1]))])
    cleaned, report = checks.clean(fr, AS_OF)
    r = report.rows
    assert r['milestones with no due date'] == 1 and r['milestones pointing at a missing project'] == 1
    assert r['projects with end date before start date'] == 1 and r['duplicate project ids'] == 1
    assert r['duplicate project-initiative links'] == 1 and r['links to a missing project or initiative'] == 1
    assert len(panel.weekly_table(cleaned, empty_owner(), AS_OF)) > 0


def test_planted_signal_is_recovered():
    p = panel.weekly_table(make_frames(250, seed=4), empty_owner(), AS_OF)
    res, _ = study.run_phase2(p, folds=5, repeats=2)
    assert res.loc['project signs / boosting', 'roc_auc'] > 0.6        # bad projects slip more, so signs must help


def test_study_is_deterministic():
    p = panel.weekly_table(make_frames(150, seed=5), empty_owner(), AS_OF)
    a, _ = study.run_phase2(p, repeats=2); b, _ = study.run_phase2(p, repeats=2)
    pd.testing.assert_frame_equal(a, b)


def test_comment_models_skipped_when_there_are_no_comments():
    p = panel.weekly_table(make_frames(150, seed=6), empty_owner(), AS_OF)
    res, _ = study.run_phase2(p, repeats=1)
    assert not any(n.startswith('comments only') or n.startswith('combined') for n in res.index)
    assert res.attrs['notes'] and 'comments' in res.attrs['notes'][0]


def test_folds_shrink_for_few_projects():
    p = panel.weekly_table(make_frames(60, seed=7), empty_owner(), AS_OF)
    res, _ = study.run_phase2(p, folds=50, repeats=1)                   # more folds than projects must not crash
    assert len(res) >= 2


def test_settings_are_validated():
    for bad in [dict(folds=1), dict(repeats=0), dict(flag_share=1.5), dict(horizon_days=3)]:
        with pytest.raises(ValueError):
            Settings(**bad)
    assert Settings(score_categories='IN PROGRESS').score_categories == ('IN PROGRESS',)


def test_empty_database_runs_cleanly(sim):
    empty = Frames(*[pd.DataFrame(columns=c) for c in [
        ['id', 'title', 'statusCategory', 'startDate', 'endDate', 'revisedEndDate', 'totalBudget', 'actualCostToDate', 'progress', 'health'],
        ['id', 'projectId', 'dueDate', 'achievedDate', 'status'], ['id', 'projectId', 'dueDate', 'status'],
        ['id', 'projectId', 'status', 'createdAt', 'decidedAt'], ['id', 'message', 'entityName', 'entityId', 'createdAt'],
        ['entityName', 'entityId', 'userId'], ['id', 'title'], ['projectId', 'initiativeId']]])
    res = run(None, '2027-03-01', frames=empty, sim=sim, text_model=StubTone())
    assert res.panel.empty and res.notes and len(res.scores) == 0


def test_full_run_on_synthetic_database(sim):
    res = run(None, '2027-03-01', Settings(repeats=2), frames=make_frames(200, seed=8), sim=sim, text_model=StubTone())
    assert res.phase2 is not None and res.phase3 is not None and len(res.scores) > 0
    assert set(res.scores.columns) >= {'risk', 'main_drivers', 'signs_outside_training_range'}
    assert res.scores.risk.between(0, 1).all()


def test_unusual_values_are_flagged_not_hidden(sim):
    fr = make_frames(40, seed=9)
    fr.projects.loc[0, 'actualCostToDate'] = 1e9                         # absurd budget burn
    res = run(None, '2027-03-01', Settings(repeats=1), frames=fr, sim=sim, text_model=StubTone())
    row = res.scores[res.scores.id == 1].iloc[0]
    assert 'budget_burn_ratio' in row.signs_outside_training_range


def test_pipeline_never_writes_to_the_database():
    for f in Path(__file__).parents[1].glob('*.py'):
        code = f.read_text().upper()
        for word in ['INSERT INTO', 'UPDATE `', 'DELETE FROM', 'DROP TABLE', 'ALTER TABLE', 'TO_SQL']:
            assert word not in code, f'{f.name} contains {word}'
