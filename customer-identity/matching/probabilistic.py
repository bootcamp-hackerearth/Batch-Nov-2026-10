import math
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
from matching.deterministic import deterministic_rule

from collections import defaultdict
from datetime import datetime, timedelta
from itertools import combinations
from uuid import uuid4

import jellyfish

import config
from models import ReviewItem, SourceRecord

NAME_WEIGHT = 0.5
ADDRESS_WEIGHT = 0.3
PATTERN_WEIGHT = 0.2

@dataclass
class MatchResult:
    decision: str
    match_rule: Optional[str]
    score: float
    name_sim: float = 0.0
    address_sim: float= 0.0
    pattern_sim: float = 0.0

def classify_score(score: float) -> str:
    if score >= config.MATCH_AUTO_THRESHOLD:
        return "merge"
    if score >= config.MATCH_REVIEW_THRESHOLD:
        return "review"
    return "no_match"

def cosine_similarity(vec_a: Dict[str, float], vec_b: Dict[str, float]) -> float:
    if not vec_a or not vec_b:
        return 0.0
    dot = sum(vec_a[k] * vec_b[k] for k in vec_a if k in vec_b)
    norm_a = math.sqrt(sum(v * v for v in vec_a.values()))
    norm_b = math.sqrt(sum(v * v for v in vec_b.values()))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)

def score_match(
        a: SourceRecord,
        b: SourceRecord,
        address_a: Optional[str] = None,
        address_b: Optional[str] = None,
        spend_a: Optional[Dict[str, float]]= None,
        spend_b: Optional[Dict[str, float]]= None,
) -> MatchResult:

        # F-02 / R-02: deterministic match (never on name alone)
    det_rule = deterministic_rule(a, b)
    if det_rule:
        return MatchResult("merge", det_rule, 1.0)

    #postcode matching(postcode should be same(F-03))
    if a.postcode is None or a.postcode != b.postcode:
        return MatchResult("no_match", None, 0.0)

    name_sim = 0.0
    if a.name_norm and b.name_norm:
        name_sim = jellyfish.jaro_winkler_similarity(a.name_norm, b.name_norm)
    if name_sim < config.NAME_SIM_MIN:
        return MatchResult("no_match", None, 0.0, name_sim)

    address_sim = 0.0
    if address_a and address_b:
        address_sim = 1.0 if address_a.strip().lower() == address_b.strip().lower() else 0.0

    pattern_sim = cosine_similarity(spend_a or {}, spend_b or {})

    score = (NAME_WEIGHT * name_sim + ADDRESS_WEIGHT * address_sim + PATTERN_WEIGHT * pattern_sim)

    decision = classify_score(score)
    rule = "probabilistic" if decision != "no_match" else None
    return MatchResult(decision, rule, round(score, 3), name_sim, address_sim, pattern_sim)


# def find_probable_matches(
#     records: List[SourceRecord],
#     now: datetime,
#     addresses: Optional[Dict[tuple, str]] = None,
#     spends: Optional[Dict[tuple, Dict[str, float]]] = None,
# ):
#     # """Returns (to_merge, to_review).
#     # to_merge: list of (record_a, record_b, MatchResult)
#     # to_review: list of ReviewItem"""
#     addresses = addresses or {}
#     spends = spends or {}

#     by_postcode = defaultdict(list)
#     for r in records:
#         if r.postcode:
#             by_postcode[r.postcode].append(r)

#     to_merge, to_review = [], []
#     for group in by_postcode.values():
#         for a, b in combinations(group, 2):
#             result = score_match(a, b,
#                                  addresses.get(a.key), addresses.get(b.key),
#                                  spends.get(a.key), spends.get(b.key))
#             if result.match_rule in ("email", "mobile"):
#                 continue                      # deterministic: F-02 handles it
#             if result.decision == "merge":
#                 to_merge.append((a, b, result))
#             elif result.decision == "review":
#                 to_review.append(ReviewItem(uuid4(), a.key, b.key, result.score, now))
#     return to_merge, to_review


def decide_review(item: ReviewItem, decision: str, reviewer: str, now: datetime) -> ReviewItem:
    if item.status != "open":
        raise ValueError("review item already decided")          # API: 409
    if decision == "merge":
        item.status = "merged"
    elif decision == "keep_separate":
        item.status = "kept_separate"
    else:
        raise ValueError("decision must be 'merge' or 'keep_separate'")
    item.decided_by = reviewer
    item.decided_at = now
    return item


# def auto_close_stale(items: List[ReviewItem], now: datetime) -> int:
#     cutoff = now - timedelta(days=config.REVIEW_AUTO_CLOSE_DAYS)
#     closed = 0
#     for item in items:
#         if item.status == "open" and item.created_at <= cutoff:
#             item.status = "auto_closed"
#             item.decided_by = "system"
#             item.decided_at = now
#             closed += 1
#     return closed


