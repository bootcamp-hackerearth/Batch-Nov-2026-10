"""Matching algorithms. Matcher is abstract; each rule is a subclass (polymorphism)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from enum import Enum
from itertools import combinations
from typing import Iterable, Iterator, NamedTuple

from core import config
from core.models import RecordKey, SourceRecord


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


class Decision(Enum):
    AUTO = "auto"
    REVIEW = "review"
    NONE = "none"


class MatchResult(NamedTuple):
    score: float
    rule: str


class CandidatePair(NamedTuple):
    a: RecordKey
    b: RecordKey
    result: MatchResult
    decision: Decision


class Matcher(ABC):
    @abstractmethod
    def match(self, a: SourceRecord, b: SourceRecord) -> MatchResult | None:
        """Return a result if this rule links the two records, else None."""


class DeterministicMatcher(Matcher):
    """F-02 / R-02: verified email on both sides OR same normalised mobile. Never name alone."""

    def match(self, a, b):
        if a.email_norm and a.email_norm == b.email_norm and a.email_verified and b.email_verified:
            return MatchResult(1.0, "verified_email")
        if a.mobile_norm and a.mobile_norm == b.mobile_norm:
            return MatchResult(1.0, "mobile")
        return None


class ProbabilisticMatcher(Matcher):
    """F-03: name similarity AND same postcode."""
    RULE = "probabilistic"

    def __init__(self, name_sim_min: float | None = None) -> None:
        self._name_sim_min = config.NAME_SIM_MIN if name_sim_min is None else name_sim_min

    def match(self, a, b):
        sim = jaro_winkler(a.name_norm, b.name_norm)
        if sim < self._name_sim_min or not a.postcode or a.postcode != b.postcode:
            return None
        # ASSUMPTION - replace with the exact formula in TDD section 15:
        # score = 0.5 * name_sim + 0.3 * same_postcode + 0.2 * same email local-part
        same_local = bool(a.email_norm and b.email_norm
                          and a.email_norm.split("@")[0] == b.email_norm.split("@")[0])
        return MatchResult(round(0.5 * sim + 0.3 + 0.2 * same_local, 2), self.RULE)


class MatchEngine:
    """Runs matchers in order (deterministic first) and applies the R-03 thresholds."""

    def __init__(self, matchers: list[Matcher] | None = None) -> None:
        self._matchers = matchers or [DeterministicMatcher(), ProbabilisticMatcher()]

    def evaluate(self, a: SourceRecord, b: SourceRecord) -> MatchResult | None:
        for matcher in self._matchers:
            result = matcher.match(a, b)
            if result:
                return result
        return None

    @staticmethod
    def decide(result: MatchResult | None) -> Decision:
        if result is None:
            return Decision.NONE
        if result.rule != ProbabilisticMatcher.RULE or result.score >= config.MATCH_AUTO_THRESHOLD:
            return Decision.AUTO
        if result.score >= config.MATCH_REVIEW_THRESHOLD:
            return Decision.REVIEW
        return Decision.NONE

    def candidate_pairs(self, records: Iterable[SourceRecord],
                        blocked: set[RecordKey] | frozenset = frozenset()) -> Iterator[CandidatePair]:
        """Generator over every record pair that is worth acting on."""
        for a, b in combinations(records, 2):
            if a.key in blocked or b.key in blocked:
                continue
            result = self.evaluate(a, b)
            decision = self.decide(result)
            if decision is not Decision.NONE:
                yield CandidatePair(a.key, b.key, result, decision)
