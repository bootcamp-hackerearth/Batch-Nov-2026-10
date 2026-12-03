"""Acceptance Test T-04: Probabilistic Thresholds (F-03, R-03).

Scenario: Probabilistic match scores fall into auto-merge, review, or no-action bands.
Input:    Scores 0.92, 0.80, 0.60
Expected: 0.92 -> 'merge', 0.80 -> 'review', 0.60 -> 'no_action'.
"""

from matching.probabilistic import classify_score


def test_t04_probabilistic_thresholds() -> None:
    assert classify_score(0.92) == "merge"
    assert classify_score(0.80) == "review"
    assert classify_score(0.60) == "no_action"
