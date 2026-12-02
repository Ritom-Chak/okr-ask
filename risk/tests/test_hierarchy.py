"""Phase 3 up the hierarchy: grouping, the significance test, and the pieces around it."""
import numpy as np
import pandas as pd
import pytest

from risk import hierarchy, panel, scoring, study
from risk.db import Frames
from risk.tests.synth import D, empty_owner, make_frames

AS_OF = D('2027-03-01')


def small_frames():
    """4 projects. Initiative 1 = {1,2}, initiative 2 = {2,3,4}. Key result A holds both initiatives, B only initiative 2.
    Objective X holds both key results."""
    fr = make_frames(4)
    fr.links = pd.DataFrame(dict(projectId=[1, 2, 2, 3, 4], initiativeId=[1, 1, 2, 2, 2]))
    fr.initiatives = pd.DataFrame(dict(id=[1, 2], title=['I1', 'I2']))
    fr.kr_links = pd.DataFrame(dict(initiativeId=[1, 2, 2], keyResultId=[10, 10, 11]))
    fr.key_results = pd.DataFrame(dict(id=[10, 11], title=['A', 'B'], objectiveId=[5, 5]))
    fr.objectives = pd.DataFrame(dict(id=[5], title=['X']))
    return fr


def members(pairs):
    return {g: sorted(d.project_id) for g, d in pairs.groupby('group_id')}


def test_groups_count_a_project_once_per_group_but_in_every_group():
    g = hierarchy.project_groups(small_frames())
    assert members(g['initiative']) == {1: [1, 2], 2: [2, 3, 4]}
    # project 2 reaches key result A through both initiatives, but is counted once
    assert members(g['key result']) == {10: [1, 2, 3, 4], 11: [2, 3, 4]}
    # both key results sit under objective X, so every project is counted once there
    assert members(g['objective']) == {5: [1, 2, 3, 4]}


def test_missing_higher_levels_give_empty_groups():
    fr = small_frames()
    fr.kr_links = fr.kr_links.iloc[0:0]
    g = hierarchy.project_groups(fr)
    assert g['key result'].empty and g['objective'].empty and not g['initiative'].empty


def test_fast_auc_matches_sklearn():
    from sklearn.metrics import roc_auc_score
    r = np.random.default_rng(1)
    y = r.integers(0, 2, 200); s = r.random(200).round(1)       # ties on purpose
    assert hierarchy.auc(y, s) == pytest.approx(roc_auc_score(y, s))
    assert np.isnan(hierarchy.auc(np.zeros(5, dtype=int), np.arange(5)))


def planted(n_groups=60, weeks=5, seed=0, better=True):
    """Group-weeks where 'at_least_one' tracks the outcome closely and 'average' is mostly noise."""
    r = np.random.default_rng(seed)
    rows = []
    for g in range(n_groups):
        for w in range(weeks):
            y = int(r.random() < 0.3)
            rows.append(dict(group_id=g, y=y, average=r.random(), worst=r.random(),
                             at_least_one=(0.6 * y + 0.4 * r.random()) if better else r.random()))
    return pd.DataFrame(rows)


def test_bootstrap_finds_a_planted_difference_and_not_a_null_one():
    real = hierarchy.paired_bootstrap(planted(), 'at_least_one', 'average', n_boot=300)
    assert real['auc_diff'] > 0.2 and real['ci_low'] > 0 and real['p_value'] < 0.01
    null = hierarchy.paired_bootstrap(planted(better=False, seed=3), 'at_least_one', 'average', n_boot=300)
    assert null['ci_low'] < 0 < null['ci_high'] and null['p_value'] > 0.05


def test_bootstrap_is_deterministic_and_interval_is_ordered():
    a = hierarchy.paired_bootstrap(planted(), 'worst', 'average', n_boot=200, seed=4)
    b = hierarchy.paired_bootstrap(planted(), 'worst', 'average', n_boot=200, seed=4)
    assert a == b and a['ci_low'] <= a['ci_high'] and 0 <= a['p_value'] <= 1


def test_holm_adjustment():
    adj = hierarchy.holm([0.01, 0.04, 0.03, np.nan])
    assert adj[0] == pytest.approx(0.03) and adj[2] == pytest.approx(0.06) and adj[1] == pytest.approx(0.06)
    assert np.isnan(adj[3]) and (adj[:3] >= np.array([0.01, 0.04, 0.03])).all()


@pytest.fixture(scope='module')
def study_outputs():
    fr = make_frames(120, seed=2)
    p = panel.weekly_table(fr, empty_owner(), AS_OF)
    _, oof = study.run_phase2(p, folds=5, repeats=2)
    return fr, p, oof


def test_levels_and_tests_on_synthetic_data(study_outputs):
    fr, p, oof = study_outputs
    levels, tests, notes = hierarchy.run_levels(p, fr, oof, repeats=2, n_boot=150)
    assert {'initiative', 'key result', 'objective'} <= set(levels.index.get_level_values('level'))
    assert set(levels.loc['initiative'].index) == {'plain average', 'worst project', 'chance at least one fails'}
    assert (levels.roc_auc.between(0, 1)).all()
    # higher levels hold more projects, so more of their weeks have trouble
    assert levels.loc['objective'].base_rate.iloc[0] >= levels.loc['initiative'].base_rate.iloc[0]
    assert len(tests) == 6 and (tests.p_adjusted >= tests.p_value).all() and set(tests.significant) <= {'yes', 'no'}
    again = hierarchy.run_levels(p, fr, oof, repeats=2, n_boot=150)[1]
    pd.testing.assert_frame_equal(tests, again)


def test_missing_levels_are_skipped_with_a_note(study_outputs):
    fr, p, oof = study_outputs
    bare = Frames(fr.projects, fr.milestones, fr.deliverables, fr.approvals, fr.comments, fr.assignees, fr.initiatives, fr.links)
    levels, tests, notes = hierarchy.run_levels(p, bare, oof, repeats=2, n_boot=150)
    assert set(levels.index.get_level_values('level')) == {'initiative'}
    assert any('key result' in n for n in notes) and any('objective' in n for n in notes)


def test_no_links_at_all_raises(study_outputs):
    fr, p, oof = study_outputs
    nothing = Frames(fr.projects, fr.milestones, fr.deliverables, fr.approvals, fr.comments, fr.assignees,
                     fr.initiatives, fr.links.iloc[0:0])
    with pytest.raises(ValueError):
        hierarchy.run_levels(p, nothing, oof, repeats=2, n_boot=150)


def test_today_roll_up_for_key_results_and_objectives():
    fr = small_frames()
    S = pd.DataFrame(dict(id=[1, 2, 3, 4], risk=[0.1, 0.2, 0.3, 0.4]))
    out = scoring.roll_up_levels(S, fr)
    kr = out['key result'].set_index('key_result')
    assert kr.loc['A', 'projects_scored'] == 4 and kr.loc['A', 'worst_project'] == pytest.approx(0.4)
    assert kr.loc['B', 'plain_average'] == pytest.approx(0.3)
    assert kr.loc['A', 'chance_at_least_one_fails'] == pytest.approx(1 - 0.9 * 0.8 * 0.7 * 0.6)
    assert out['objective'].iloc[0].projects_scored == 4
    assert out['key result'].iloc[0].key_result == 'A'          # sorted by chance at least one fails


def test_full_run_covers_the_hierarchy_and_saves_it(tmp_path):
    from risk import pipeline, tone
    from risk.tests.synth import StubTone
    sim = tone.simulated_data('default')
    res = pipeline.run(None, '2027-03-01', pipeline.Settings(repeats=2, bootstrap=100), frames=make_frames(200, seed=8),
                       sim=sim, text_model=StubTone())
    assert res.phase3 is not None and res.phase3_levels is not None and res.phase3_tests is not None
    assert {'key result', 'objective'} <= set(res.hierarchy_scores)
    out = pipeline.save(res, tmp_path)
    for name in ['phase3_levels.csv', 'phase3_tests.csv', 'key_result_scores.csv', 'objective_scores.csv', 'summary.md']:
        assert (out / name).exists()
    assert 'paired bootstrap' in (out / 'summary.md').read_text()
    with pytest.raises(ValueError):
        pipeline.Settings(bootstrap=10)
