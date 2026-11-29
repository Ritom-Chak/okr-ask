"""Phase 2, step 2: the prediction models and the signal groups compared in RQ1.

Signal groups
  structured     everything except comments (overdue items, approvals, dates, budget, progress, people)
  comments_only  comment volume and tone only
  combined       both

Models
  logistic       logistic regression on scaled features (simple, explainable)
  boosting       gradient boosted trees (can pick up interactions and thresholds)

Both use class_weight='balanced' because only about 6% of snapshots are positive.
"""

from __future__ import annotations

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .defs import FEATURES

COMMENT_FEATURES = ('comment_count_4w', 'sent_mean_4w', 'sent_delta_4w')
STRUCTURED_FEATURES = tuple(f for f in FEATURES if f not in COMMENT_FEATURES)

SIGNAL_GROUPS = {
    'structured': STRUCTURED_FEATURES,
    'comments_only': COMMENT_FEATURES,
    'combined': tuple(FEATURES),
}


def make_model(kind: str, seed: int):
    if kind == 'logistic':
        return make_pipeline(
            SimpleImputer(strategy='median', add_indicator=True),
            StandardScaler(),
            LogisticRegression(max_iter=2000, class_weight='balanced'),
        )
    if kind == 'boosting':
        # Fixed number of rounds: early stopping would split snapshots at random and leak across projects.
        return HistGradientBoostingClassifier(
            learning_rate=0.05, max_iter=200, max_depth=4, l2_regularization=1.0,
            class_weight='balanced', early_stopping=False, random_state=seed,
        )
    raise ValueError(f'unknown model {kind!r}')


MODEL_KINDS = ('logistic', 'boosting')


def matrix(rows: list[dict], columns: tuple[str, ...]) -> np.ndarray:
    """Rows to a float matrix. Missing values become NaN."""
    def num(v):
        return np.nan if v is None or v == '' else float(v)
    return np.array([[num(r[c]) for c in columns] for r in rows], dtype=float)


def labels(rows: list[dict]) -> np.ndarray:
    return np.array([int(r['y_4w']) for r in rows])
