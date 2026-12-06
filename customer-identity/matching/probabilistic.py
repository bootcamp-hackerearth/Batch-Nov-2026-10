"""Probabilistic matching & review queue (F-03, R-03, T-04) for RET-CP-04."""

import sys
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

_PROJECT_DIR = Path(__file__).resolve().parent.parent
if str(_PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(_PROJECT_DIR))

from config import (
    MATCH_AUTO_THRESHOLD,
    MATCH_REVIEW_THRESHOLD,
    NAME_SIM_MIN,
    REVIEW_AUTO_CLOSE_DAYS,
)
from matching.base import BaseMatcher
from matching.deterministic import DeterministicMatcher
from matching.scoring import cosine_similarity, jaro_winkler_similarity
from models import SourceRecord


@dataclass
class ReviewQueueItem:
    """Probabilistic borderline match awaiting human review (TDD Section 16)."""

    record_a_key: tuple[str, str]
    record_b_key: tuple[str, str]
    score: float
    review_id: str = field(default_factory=lambda: str(uuid4()))
    status: str = "open"  # open -> merged | kept_separate | auto_closed
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    decided_at: datetime | None = None
    reviewer: str | None = None


def classify_score(score: float) -> str:
    """Apply R-03 thresholds: >=0.90 merge, 0.70..0.89 review, <0.70 no_action (T-04)."""
    if score >= MATCH_AUTO_THRESHOLD:
        return "merge"
    if score >= MATCH_REVIEW_THRESHOLD:
        return "review"
    return "no_action"


class ProbabilisticMatcher(BaseMatcher):
    """Evaluates non-deterministic candidates and manages the review queue."""

    def __init__(self) -> None:
        super().__init__("probabilistic")
        self.review_queue: dict[str, ReviewQueueItem] = {}

    def score_pair(
        self,
        rec_a: SourceRecord,
        rec_b: SourceRecord,
        address_a: str = "",
        address_b: str = "",
        spend_a: dict[str, float] | None = None,
        spend_b: dict[str, float] | None = None,
    ) -> tuple[float, str] | None:
        """Compute probabilistic score for two records without a deterministic match."""
        if DeterministicMatcher.check_pair(rec_a, rec_b) is not None:
            return None
        if not (rec_a.postcode and rec_a.postcode == rec_b.postcode):
            return None

        name_sim = jaro_winkler_similarity(rec_a.name_norm, rec_b.name_norm)
        if name_sim < NAME_SIM_MIN:
            return None

        addr_sim = 1.0 if (address_a and address_a.strip().upper() == address_b.strip().upper()) else 0.0
        pattern_sim = cosine_similarity(spend_a or {}, spend_b or {})
        score = round(0.5 * name_sim + 0.3 * addr_sim + 0.2 * pattern_sim, 3)
        action = classify_score(score)

        if action == "review":
            item = ReviewQueueItem(
                record_a_key=rec_a.primary_key,
                record_b_key=rec_b.primary_key,
                score=score,
            )
            self.review_queue[item.review_id] = item

        return score, action

    def decide_review(self, review_id: str, decision: str, reviewer: str) -> ReviewQueueItem:
        """Accept ('merge') or reject ('keep_separate') a queued match."""
        item = self.review_queue.get(review_id)
        if item is None:
            raise KeyError(f"Unknown review_id: {review_id}")
        if item.status != "open":
            raise ValueError(f"Review item {review_id} already decided ({item.status})")

        norm_decision = decision.strip().lower()
        if norm_decision == "merge":
            item.status = "merged"
        elif norm_decision == "keep_separate":
            item.status = "kept_separate"
        else:
            raise ValueError("decision must be 'merge' or 'keep_separate'")

        item.reviewer = reviewer.strip()
        item.decided_at = datetime.now(timezone.utc)
        return item

    def auto_close_expired(self, now: datetime | None = None) -> list[ReviewQueueItem]:
        """Auto-close open review items older than REVIEW_AUTO_CLOSE_DAYS (TDD Section 16)."""
        now = now or datetime.now(timezone.utc)
        cutoff = now - timedelta(days=REVIEW_AUTO_CLOSE_DAYS)
        closed: list[ReviewQueueItem] = []
        for item in self.review_queue.values():
            if item.status == "open" and item.created_at <= cutoff:
                item.status = "auto_closed"
                item.decided_at = now
                closed.append(item)
        return closed