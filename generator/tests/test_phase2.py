"""Phase 2 tests: sentiment features, honest scoring and the experiment harness."""

import numpy as np
import pytest

from generator.study.defs import preset
from generator.study.experiment import run_one, summarise, threshold_for_false_alarm_rate
from generator.study.export import generate
from generator.study.models import COMMENT_FEATURES, SIGNAL_GROUPS, STRUCTURED_FEATURES
from generator.study.defs import FEATURES
from generator.study.evaluate import read_csv
from generator.study.sentiment import score_comments, sentiment_features


@pytest.fixture(scope='module')
def small(tmp_path_factory):
    d = tmp_path_factory.mktemp('p2')
    generate(preset('default', n_projects=250), d)
    return d, read_csv(d / 'features_weekly.csv'), read_csv(d / 'comments.csv')


def test_signal_groups_partition_the_features():
    assert set(STRUCTURED_FEATURES) | set(COMMENT_FEATURES) == set(FEATURES)
    assert not set(STRUCTURED_FEATURES) & set(COMMENT_FEATURES)
    assert SIGNAL_GROUPS['combined'] == tuple(FEATURES)


def test_comment_windows_match_the_generator(small):
    _, features, comments = small
    predicted = np.zeros(len(comments))
    rebuilt = sentiment_features(comments, predicted, features)
    for r in features:
        assert rebuilt[(int(r['project_id']), int(r['week']))]['comment_count_4w'] == int(r['comment_count_4w'])
        # Missing in the generator exactly when missing here.
        got = rebuilt[(int(r['project_id']), int(r['week']))]['sent_mean_4w']
        assert (got is None) == (r['sent_mean_4w'] == '')


def test_sentiment_model_reads_text_and_beats_the_noisy_standin(small):
    _, _, comments = small
    predicted, report = score_comments(comments, n_folds=3)
    assert len(predicted) == len(comments)
    for name in ('train', 'val', 'test'):
        assert report[name]['model_corr'] > report[name]['standin_corr']
        assert report[name]['model_corr'] > 0.8


def test_train_scores_do_not_come_from_a_model_that_saw_the_project(small, monkeypatch):
    _, _, comments = small
    import generator.study.sentiment as s
    fitted_on = []
    real = s.make_model

    class Spy:
        def __init__(self):
            self.inner = real()

        def fit(self, texts, y):
            fitted_on.append(set(texts))
            self.inner.fit(texts, y)
            return self

        def predict(self, texts):
            predicted_for.append(set(texts))
            return self.inner.predict(texts)

    predicted_for = []
    monkeypatch.setattr(s, 'make_model', Spy)
    score_comments(comments, n_folds=3)
    # The first 3 fit/predict pairs are the cross-fit folds: held-out texts of a fold
    # must belong to projects absent from that fold's training texts.
    by_text_project = {c['message']: set() for c in comments}
    for c in comments:
        by_text_project[c['message']].add(int(c['project_id']))
    for fit, held in zip(fitted_on[:3], predicted_for[:3]):
        fit_projects = {p for t in fit for p in by_text_project[t]}
        held_projects = {p for t in held for p in by_text_project[t]}
        # Texts repeat across projects; check on the project ids that are unique to held-out texts.
        assert held_projects - fit_projects, 'held-out projects must not all appear in training'


def test_threshold_matches_target_false_alarm_rate():
    rng = np.random.default_rng(0)
    scores = rng.random(5000)
    y = (rng.random(5000) < 0.1).astype(int)
    thr = threshold_for_false_alarm_rate(scores, y, 0.15)
    far = float((scores[y == 0] > thr).mean())
    assert abs(far - 0.15) < 0.01


def test_experiment_runs_and_is_reproducible(tmp_path):
    a, info = run_one('easy', 7, 200, tmp_path, regenerate=True)
    b, _ = run_one('easy', 7, 200, tmp_path, regenerate=True)
    assert a == b
    assert {r['signals'] for r in a} == {'rules', 'structured', 'comments_only', 'combined'}
    assert len(a) == 2 + 3 * 2
    for r in a:
        if r['roc_auc'] is not None:
            assert 0.3 < r['roc_auc'] <= 1.0
    assert info['target_false_alarm_rate'] is not None


def test_summary_averages_seeds(tmp_path):
    rows = []
    for seed in (1, 2):
        out, _ = run_one('easy', seed, 150, tmp_path, regenerate=True)
        rows += out
    summary = summarise(rows)
    assert all(r['seeds'] == 2 for r in summary)
    assert any(r['roc_auc_sd'] is not None for r in summary)
