"""Pure Match Scoring algorithm (F-02, F-03) following RET-CP-04 TDD Section 15."""

import math
import sys
from collections import Counter, namedtuple
from pathlib import Path

# Allow direct execution from repo root even though folder name uses a hyphen
_PROJECT_DIR = Path(__file__).resolve().parent.parent
if str(_PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(_PROJECT_DIR))

from config import MATCH_AUTO_THRESHOLD, MATCH_REVIEW_THRESHOLD, NAME_SIM_MIN
from models import SourceRecord

MatchResult = namedtuple(
    "MatchResult",
    ["candidate_key", "match_rule", "score", "decision", "name_sim"],
)


def jaro_winkler_similarity(s1: str, s2: str) -> float:
    """Compute Jaro-Winkler similarity (0.0 to 1.0) between two normalised strings."""
    if not s1 or not s2:
        return 0.0
    if s1 == s2:
        return 1.0

    len1, len2 = len(s1), len(s2)
    match_window = max(len1, len2) // 2 - 1
    if match_window < 0:
        match_window = 0

    s1_matches = [False] * len1
    s2_matches = [False] * len2
    matches = 0

    for i in range(len1):
        start = max(0, i - match_window)
        end = min(i + match_window + 1, len2)
        for j in range(start, end):
            if not s2_matches[j] and s1[i] == s2[j]:
                s1_matches[i] = True
                s2_matches[j] = True
                matches += 1
                break

    if matches == 0:
        return 0.0

    transpositions = 0
    k = 0
    for i in range(len1):
        if s1_matches[i]:
            while not s2_matches[k]:
                k += 1
            if s1[i] != s2[k]:
                transpositions += 1
            k += 1

    jaro = (
        (matches / len1)
        + (matches / len2)
        + ((matches - transpositions / 2.0) / matches)
    ) / 3.0

    # Winkler prefix boost (up to 4 matching leading characters, scaling factor 0.1)
    prefix = 0
    for ch1, ch2 in zip(s1[:4], s2[:4]):
        if ch1 == ch2:
            prefix += 1
        else:
            break

    return jaro + prefix * 0.1 * (1.0 - jaro)


def cosine_similarity(vec_a: dict[str, float], vec_b: dict[str, float]) -> float:
    """Compute cosine similarity between two category spend vectors."""
    if not vec_a or not vec_b:
        return 0.0

    dot_product = sum(vec_a.get(cat, 0.0) * vec_b.get(cat, 0.0) for cat in set(vec_a) & set(vec_b))
    norm_a = math.sqrt(sum(v * v for v in vec_a.values()))
    norm_b = math.sqrt(sum(v * v for v in vec_b.values()))

    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot_product / (norm_a * norm_b)


def find_candidates(record: SourceRecord, existing_records: list[SourceRecord]) -> list[SourceRecord]:
    """Filter records sharing postcode, mobile_norm, or email_norm (excluding self)."""
    candidates: list[SourceRecord] = []
    for cand in existing_records:
        if cand.primary_key == record.primary_key:
            continue
        same_postcode = bool(record.postcode and cand.postcode == record.postcode)
        same_mobile = bool(record.mobile_norm and cand.mobile_norm == record.mobile_norm)
        same_email = bool(record.email_norm and cand.email_norm == record.email_norm)
        if same_postcode or same_mobile or same_email:
            candidates.append(cand)
    return candidates


def score_match(
    record: SourceRecord,
    existing_records: list[SourceRecord],
    address_lines: dict[tuple[str, str], str] | None = None,
    spend_vectors: dict[tuple[str, str], dict[str, float]] | None = None,
) -> list[MatchResult]:
    """Pure function implementing TDD Section 15 Match scoring (F-02, F-03)."""
    address_lines = address_lines or {}
    spend_vectors = spend_vectors or {}
    candidates = find_candidates(record, existing_records)

    # Step 1: Deterministic match check (F-02) - stop on first score 1.0 match
    for cand in candidates:
        both_emails_verified = (
            record.email_verified
            and cand.email_verified
            and record.email_norm is not None
            and record.email_norm == cand.email_norm
        )
        if both_emails_verified:
            return [MatchResult(cand.primary_key, "email", 1.0, "merge", 1.0)]

        same_mobile = record.mobile_norm is not None and record.mobile_norm == cand.mobile_norm
        if same_mobile:
            return [MatchResult(cand.primary_key, "mobile", 1.0, "merge", 1.0)]

    # Step 2: Probabilistic scoring (F-03)
    results: list[MatchResult] = []
    rec_addr = address_lines.get(record.primary_key, "").strip().upper()
    rec_vec = spend_vectors.get(record.primary_key, {})

    for cand in candidates:
        # F-03 requires same postcode and name_sim >= 0.85
        if not (record.postcode and cand.postcode == record.postcode):
            continue

        name_sim = jaro_winkler_similarity(record.name_norm, cand.name_norm)
        if name_sim < NAME_SIM_MIN:
            continue

        cand_addr = address_lines.get(cand.primary_key, "").strip().upper()
        address_sim = 1.0 if (rec_addr and rec_addr == cand_addr) else 0.0
        pattern_sim = cosine_similarity(rec_vec, spend_vectors.get(cand.primary_key, {}))

        score = round(0.5 * name_sim + 0.3 * address_sim + 0.2 * pattern_sim, 3)

        if score >= MATCH_AUTO_THRESHOLD:
            decision = "merge"
        elif score >= MATCH_REVIEW_THRESHOLD:
            decision = "review"
        else:
            decision = "no_match"

        results.append(
            MatchResult(cand.primary_key, "probabilistic", score, decision, round(name_sim, 3))
        )

    # Rank highest-scoring candidates first
    return sorted(results, key=lambda item: item.score, reverse=True)


if __name__ == "__main__":
    existing = [
        SourceRecord(
            source_system="pos",
            source_id="POS-001",
            mobile_norm="+919876543210",
            email_norm="ananya.rao@example.com",
            email_verified=True,
            name_norm="Ananya Rao",
            postcode="560001",
        ),
        SourceRecord(
            source_system="ecom",
            source_id="ECOM-002",
            mobile_norm="+919111111111",
            email_norm="rohan.m@example.com",
            email_verified=False,
            name_norm="Rohan Mehta",
            postcode="560001",
        ),
        SourceRecord(
            source_system="loyalty",
            source_id="LOY-003",
            mobile_norm="+919222222222",
            email_norm=None,
            email_verified=False,
            name_norm="Rohan Mehtha",
            postcode="560001",
        ),
    ]

    # Case 1: Deterministic match by verified email
    new_email_match = SourceRecord(
        source_system="ecom",
        source_id="ECOM-901",
        email_norm="ananya.rao@example.com",
        email_verified=True,
        name_norm="A Rao",
        postcode="560001",
    )

    # Case 2: Probabilistic match (typo in name, same postcode, matching address & spend)
    new_prob_match = SourceRecord(
        source_system="pos",
        source_id="POS-902",
        mobile_norm="+919999999999",
        email_norm="other@example.com",
        email_verified=False,
        name_norm="Rohan Mehtaa",
        postcode="560001",
    )

    addresses = {
        ("ecom", "ECOM-002"): "12 MG Road",
        ("pos", "POS-902"): "12 MG Road",
        ("loyalty", "LOY-003"): "99 Brigade Road",
    }
    spends = {
        ("ecom", "ECOM-002"): {"Apparel": 8000.0, "Footwear": 2000.0},
        ("pos", "POS-902"): {"Apparel": 4000.0, "Footwear": 1000.0},
        ("loyalty", "LOY-003"): {"Groceries": 5000.0},
    }

    res1 = score_match(new_email_match, existing, addresses, spends)
    res2 = score_match(new_prob_match, existing, addresses, spends)

    print("Deterministic Match Result:", res1)
    print("Probabilistic Match Results (sorted):", res2)
    print("Decision Counts:", Counter(r.decision for r in res1 + res2))
