import math
from dataclasses import dataclass
from typing import Dict, Optional

import jellyfish

import config
from models import SourceRecord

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

    if (a.email_verified and b.email_verified and a.email_norm is not None and a.email_norm == b.email_norm):
        return MatchResult("merge", "email", 1.0)
    if a.mobile_norm is not None and a.mobile_norm == b.mobile_norm:
        return MatchResult("merge", "mobile", 1.0)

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
