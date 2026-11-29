import copy
import hashlib
import math
import pytest

from generator.study.defs import CAUSES, FEATURES, HORIZON_WEEKS, preset
from generator.study.evaluate import BASELINES, evaluate, read_csv
from generator.study.export import assign_splits, build_hierarchy, generate
from generator.study.simulate import features_at, simulate_project, snapshots, static_of


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture(scope='module')
def default_run(tmp_path_factory):
    out = tmp_path_factory.mktemp('study_default')
    cfg = preset('default', n_projects=800)
    summary = generate(cfg, out)
    return cfg, out, summary


def test_same_seed_gives_identical_files(tmp_path):
    cfg = preset('default', n_projects=60)
    generate(cfg, tmp_path / 'a')
    generate(cfg, tmp_path / 'b')
    for name in ('features_weekly.csv', 'project_outcome.csv', 'comments.csv', 'project_latent.csv'):
        assert digest(tmp_path / 'a' / name) == digest(tmp_path / 'b' / name)


def test_different_seed_changes_the_data(tmp_path):
    generate(preset('default', n_projects=60, seed=1), tmp_path / 'a')
    generate(preset('default', n_projects=60, seed=2), tmp_path / 'b')
    assert digest(tmp_path / 'a' / 'features_weekly.csv') != digest(tmp_path / 'b' / 'features_weekly.csv')


def test_default_prevalence_is_in_target_range(default_run):
    _, _, summary = default_run
    assert 0.20 <= summary['went_wrong_share'] <= 0.35


def test_hidden_causes_never_appear_in_features(default_run):
    _, out, _ = default_run
    header = open(out / 'features_weekly.csv', encoding='utf-8').readline().strip().split(',')
    allowed = {'project_id', 'week', 'week_start', 'y_4w', 'split', *FEATURES}
    assert set(header) == allowed
    for name in header:
        assert not any(cause in name for cause in CAUSES)
        assert 'strength' not in name and 'onset' not in name and 'went_wrong' not in name


def test_features_use_only_data_up_to_the_snapshot_week():
    cfg = preset('default')
    checked = 0
    for pid in range(1, 40):
        sim = simulate_project(cfg, pid)
        static = static_of(sim)
        original = {r['week']: r for r in snapshots(sim)}
        for t, row in original.items():
            # Recomputing from the past only must match the stored features.
            assert {k: row[k] for k in FEATURES} == features_at(static, sim.events[: t + 1])
            checked += 1
        # Corrupt every week after t: the snapshot at t must not change.
        for t in list(original)[::5]:
            tampered = copy.deepcopy(sim)
            for e in tampered.events[t + 1:]:
                e.overdue_milestones = 999
                e.observed_scores = [-1.0] * 5
                e.budget_burn_ratio = 9.9
            assert {r['week']: r for r in snapshots(tampered)}[t] == original[t]
    assert checked > 100


def test_no_snapshot_at_or_after_trouble_start():
    cfg = preset('default')
    for pid in range(1, 120):
        sim = simulate_project(cfg, pid)
        if sim.trouble_week is None:
            continue
        assert all(r['week'] < sim.trouble_week for r in snapshots(sim))


def test_label_means_trouble_within_four_weeks():
    cfg = preset('default')
    for pid in range(1, 150):
        sim = simulate_project(cfg, pid)
        for r in snapshots(sim):
            if not sim.went_wrong:
                assert r['y_4w'] == 0
            else:
                assert r['y_4w'] == int(1 <= sim.trouble_week - r['week'] <= HORIZON_WEEKS)


def test_went_wrong_means_late_or_over_budget():
    cfg = preset('default')
    for pid in range(1, 200):
        sim = simulate_project(cfg, pid)
        assert sim.went_wrong == (sim.late or sim.over_budget)
        if sim.late:
            assert sim.final_end > sim.planned_end
        if sim.over_budget:
            assert sim.final_spend > sim.planned_budget


def test_delay_between_cause_and_trouble_matches_config():
    cfg = preset('default')
    diffs = []
    for pid in range(1, 500):
        sim = simulate_project(cfg, pid)
        if sim.went_wrong and not sim.surprise and 5 < sim.trouble_week < sim.duration_weeks - 1:
            first = min(c.onset_week for c in sim.causes.values())
            diffs.append(sim.trouble_week - first)
    lo, hi = math.ceil(cfg.delay_days[0] / 7), math.ceil(cfg.delay_days[1] / 7)
    assert len(diffs) > 30
    assert all(lo <= d <= hi for d in diffs)


def test_splits_are_by_project_and_roughly_60_20_20(default_run):
    cfg, out, _ = default_run
    features = read_csv(out / 'features_weekly.csv')
    seen = {}
    for r in features:
        assert seen.setdefault(r['project_id'], r['split']) == r['split']
    splits = assign_splits(cfg)
    share = {s: sum(1 for v in splits.values() if v == s) / len(splits) for s in ('train', 'val', 'test')}
    assert abs(share['train'] - 0.6) < 0.05 and abs(share['val'] - 0.2) < 0.05


def test_hierarchy_covers_every_project_once():
    cfg = preset('default', n_projects=120)
    rows = build_hierarchy(cfg)
    assert sorted(r['project_id'] for r in rows) == list(range(1, 121))
    assert all(r['initiative_id'] >= 1 and r['key_result_id'] >= 1 and r['objective_id'] >= 1 for r in rows)


def separation(cfg, n=600):
    """Standardised gap in 4-week sentiment change between warning and normal snapshots."""
    pos, neg = [], []
    for pid in range(1, n + 1):
        for r in snapshots(simulate_project(cfg, pid)):
            v = r['sent_delta_4w']
            if v is None:
                continue
            (pos if r['y_4w'] else neg).append(v)
    mean = lambda xs: sum(xs) / len(xs)
    sd = (sum((x - mean(neg)) ** 2 for x in neg) / len(neg)) ** 0.5
    return (mean(neg) - mean(pos)) / sd


def test_hard_preset_has_weaker_signs_than_easy():
    assert separation(preset('easy')) > separation(preset('hard'))


def test_alt_generator_is_a_different_world():
    a = [r['sent_mean_4w'] for r in snapshots(simulate_project(preset('default'), 3))]
    b = [r['sent_mean_4w'] for r in snapshots(simulate_project(preset('alt_generator'), 3))]
    assert a != b


def test_baselines_report_real_metrics(default_run):
    _, out, _ = default_run
    features = [r for r in read_csv(out / 'features_weekly.csv') if r['split'] == 'val']
    outcomes = [o for o in read_csv(out / 'project_outcome.csv') if o['split'] == 'val']
    for rule in BASELINES.values():
        result = evaluate(features, outcomes, rule)
        assert result['snapshots'] == len(features)
        assert 0 <= result['recall'] <= 1
        assert 0 <= result['false_alarm_rate'] <= 1
    # Never warn: catches nothing, raises no alarms.
    nothing = evaluate(features, outcomes, lambda row: False)
    assert nothing['recall'] == 0 and nothing['false_alarm_rate'] == 0
    # Always warn: catches everything, alarms on every normal snapshot.
    everything = evaluate(features, outcomes, lambda row: True)
    assert everything['recall'] == 1 and everything['false_alarm_rate'] == 1
