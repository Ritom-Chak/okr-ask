"""Placeholder sentiment scorer.

A lexicon model (VADER) stands in until the trained sentiment pipeline writes to
the comment_sentiment table. Scores are in [-1, 1]. Same label thresholds as the
generator's ground truth, so the two can be compared.
"""

from __future__ import annotations

from functools import lru_cache

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

_analyzer = SentimentIntensityAnalyzer()


@lru_cache(maxsize=20000)
def score(text: str) -> float:
    return round(_analyzer.polarity_scores(text)['compound'], 3)


def label(value: float) -> str:
    if value <= -0.2:
        return 'Negative'
    if value >= 0.2:
        return 'Positive'
    return 'Neutral'
