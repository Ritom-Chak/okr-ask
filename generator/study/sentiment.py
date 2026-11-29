"""Phase 2, step 1: a sentiment model that reads comment text.

Phase 1 used a noisy number (observed_score) as a stand-in for a sentiment model. Here a real model
learns from the TRAIN projects' comments to predict how positive or negative a comment is, then scores
every comment. Those scores replace sent_mean_4w and sent_delta_4w.

Rules that keep it honest:
- The model is fitted on train comments only.
- Train comments are scored with cross-fitting by project (a project's comments are never scored by a
  model that saw that project), so train features look like val and test features.
- Weekly windows match the generator: recent = weeks t-3..t, previous = weeks t-7..t-4.

Caveat for the write-up: the comment text is generated from templates by tone, so a text model can
recover tone very well. That says the pipeline works, not that real comments are this clean.
"""

from __future__ import annotations

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import Ridge
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline

from .defs import HORIZON_WEEKS


def make_model() -> Pipeline:
    return Pipeline([
        ('tfidf', TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True)),
        ('ridge', Ridge(alpha=1.0)),
    ])


def score_comments(comments: list[dict], n_folds: int = 5) -> tuple[np.ndarray, dict]:
    """Return one predicted tone per comment (same order) and a quality report."""
    texts = np.array([c['message'] for c in comments], dtype=object)
    target = np.array([float(c['intended_score']) for c in comments])
    observed = np.array([float(c['observed_score']) for c in comments])
    groups = np.array([int(c['project_id']) for c in comments])
    split = np.array([c['split'] for c in comments])

    train = np.where(split == 'train')[0]
    predicted = np.zeros(len(comments))

    # Train comments: cross-fitted, grouped by project.
    folds = GroupKFold(n_splits=n_folds)
    for fit_idx, hold_idx in folds.split(train, groups=groups[train]):
        model = make_model().fit(texts[train[fit_idx]], target[train[fit_idx]])
        predicted[train[hold_idx]] = model.predict(texts[train[hold_idx]])

    # Val and test comments: one model fitted on all train comments.
    final = make_model().fit(texts[train], target[train])
    other = np.where(split != 'train')[0]
    predicted[other] = final.predict(texts[other])

    report = {}
    for name in ('train', 'val', 'test'):
        idx = split == name
        if not idx.any():
            continue
        report[name] = {
            'model_corr': round(float(np.corrcoef(predicted[idx], target[idx])[0, 1]), 3),
            'model_mae': round(float(np.mean(np.abs(predicted[idx] - target[idx]))), 3),
            'standin_corr': round(float(np.corrcoef(observed[idx], target[idx])[0, 1]), 3),
        }
    return predicted, report


def sentiment_features(comments: list[dict], predicted: np.ndarray, snapshots: list[dict]) -> dict:
    """Recompute comment_count_4w, sent_mean_4w, sent_delta_4w for each (project, week) snapshot."""
    by_project: dict[int, list[tuple[int, float]]] = {}
    for c, p in zip(comments, predicted):
        by_project.setdefault(int(c['project_id']), []).append((int(c['week']), float(p)))

    out = {}
    for s in snapshots:
        pid, t = int(s['project_id']), int(s['week'])
        items = by_project.get(pid, [])
        recent = [p for w, p in items if t - (HORIZON_WEEKS - 1) <= w <= t]
        before = [p for w, p in items if t - 2 * HORIZON_WEEKS + 1 <= w <= t - HORIZON_WEEKS]
        now_mean = sum(recent) / len(recent) if recent else None
        before_mean = sum(before) / len(before) if before else None
        out[(pid, t)] = {
            'comment_count_4w': len(recent),
            'sent_mean_4w': now_mean,
            'sent_delta_4w': None if now_mean is None or before_mean is None else now_mean - before_mean,
        }
    return out
