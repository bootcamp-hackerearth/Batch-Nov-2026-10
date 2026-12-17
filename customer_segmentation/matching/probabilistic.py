"""F-02 deterministic and F-03 probabilistic matching. Pure functions: no database here."""
from __future__ import annotations

from itertools import combinations

from matching.deterministic import deterministic_match

def jaro(s1: str, s2: str) -> float:
    if s1 == s2:
        return 1.0 if s1 else 0.0
    if not s1 or not s2:
        return 0.0
    window = max(max(len(s1), len(s2)) // 2 - 1, 0)
    m1, m2, matches = [False] * len(s1), [False] * len(s2), 0
    for i, c in enumerate(s1):
        for j in range(max(0, i - window), min(len(s2), i + window + 1)):
            if not m2[j] and s2[j] == c:
                m1[i] = m2[j] = True
                matches += 1
                break
    if not matches:
        return 0.0
    k = transposed = 0
    for i in range(len(s1)):
        if m1[i]:
            while not m2[k]:
                k += 1
            if s1[i] != s2[k]:
                transposed += 1
            k += 1
    t = transposed / 2
    return (matches / len(s1) + matches / len(s2) + (matches - t) / matches) / 3


def jaro_winkler(s1: str, s2: str, p: float = 0.1) -> float:
    j = jaro(s1, s2)
    prefix = 0
    for a, b in zip(s1[:4], s2[:4]):
        if a != b:
            break
        prefix += 1
    return j + prefix * p * (1 - j)


def probabilistic_match(a, b, name_sim_min: float = 0.85):
    sim = jaro_winkler(a.name_norm, b.name_norm)
    if sim < name_sim_min or not a.postcode or a.postcode != b.postcode:
        return None
    # ASSUMPTION - replace with the exact formula in TDD section 15:
    # score = 0.5 * name_sim + 0.3 * same_postcode + 0.2 * same email local-part
    same_local = bool(a.email_norm and b.email_norm
                      and a.email_norm.split("@")[0] == b.email_norm.split("@")[0])
    return (round(0.5 * sim + 0.3 + 0.2 * same_local, 2), "probabilistic")


def evaluate(a, b, name_sim_min: float = 0.85):
    """Deterministic first; probabilistic only when there is no deterministic match."""
    return deterministic_match(a, b) or probabilistic_match(a, b, name_sim_min)


def decide(result, auto: float = 0.90, review: float = 0.70) -> str:
    """R-03: >= 0.90 merges automatically, 0.70-0.89 goes to review, below that no match."""
    if result is None:
        return "none"
    score, rule = result
    if rule != "probabilistic" or score >= auto:
        return "auto"
    if score >= review:
        return "review"
    return "none"


def candidate_pairs(records, blocked=frozenset(), name_sim_min=0.85, auto=0.90, review=0.70):
    """Generator: yields (a, b, result, decision) for every pair worth acting on."""
    for a, b in combinations(records, 2):
        if (a.source_system, a.source_id) in blocked or (b.source_system, b.source_id) in blocked:
            continue
        result = evaluate(a, b, name_sim_min)
        decision = decide(result, auto, review)
        if decision != "none":
            yield a, b, result, decision
