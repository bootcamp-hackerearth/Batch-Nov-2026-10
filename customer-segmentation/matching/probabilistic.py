import re
from itertools import combinations
from difflib import SequenceMatcher

def match_decision(score: float) -> str:
    """Determine the action based on a match score."""

    if score >= 0.90:
        return "auto_merge"

    if score >= 0.70:
        return "review"

    return "no_action"

def jaro_winkler(first: str, second: str) -> float:
    # Calculate similarity between two names

    if first == second:
        return 1.0

    if not first or not second:
        return 0.0

    match_distance = max(len(first), len(second)) // 2 - 1
    match_distance = max(0, match_distance)

    first_matches = [False] * len(first)
    second_matches = [False] * len(second)

    matches = 0
    transpositions = 0

    for i in range(len(first)):
        start = max(0, i - match_distance)
        end = min(i + match_distance + 1, len(second))

        for j in range(start, end):
            if second_matches[j] or first[i] != second[j]:
                continue

            first_matches[i] = True
            second_matches[j] = True
            matches += 1
            break

    if matches == 0:
        return 0.0

    matched_first = [
        first[i] for i in range(len(first))
        if first_matches[i]
    ]

    matched_second = [
        second[i] for i in range(len(second))
        if second_matches[i]
    ]

    for char1, char2 in zip(matched_first, matched_second):
        if char1 != char2:
            transpositions += 1

    transpositions /= 2

    jaro = (
        matches / len(first)
        + matches / len(second)
        + (matches - transpositions) / matches
    ) / 3

    prefix = 0

    for char1, char2 in zip(first[:4], second[:4]):
        if char1 == char2:
            prefix += 1
        else:
            break

    return jaro + (prefix * 0.1 * (1 - jaro))


def address_similarity(first: str, second: str) -> float:
    # Compare two normalised addresses

    first = re.sub(r"[^a-z0-9]", "", first.lower())
    second = re.sub(r"[^a-z0-9]", "", second.lower())

    if not first or not second:
        return 0.0

    return SequenceMatcher(None, first, second).ratio()


def purchase_similarity(first: str, second: str) -> float:
    # Compare purchase categories using Jaccard similarity

    first_set = set(first.lower().split())
    second_set = set(second.lower().split())

    if not first_set or not second_set:
        return 0.0

    return len(first_set & second_set) / len(first_set | second_set)


def find_probabilistic_matches(
    records: list[dict],
    deterministic_matches: list[dict]
) -> list[dict]:
    
    # Find possible customer matches using similarity scores

    matches = []

    deterministic_pairs = set()
    deterministic_records = set()

    for match in deterministic_matches:
        
        first_key = (
            match["record_1"]["source_system"],
            match["record_1"]["source_id"]
        )

        second_key = (
            match["record_2"]["source_system"],
            match["record_2"]["source_id"]
        )

        deterministic_pairs.add(frozenset([first_key, second_key]))
        deterministic_records.add(first_key)
        deterministic_records.add(second_key)

    for first, second in combinations(records, 2):

        first_key = (first["source_system"], first["source_id"])
        second_key = (second["source_system"], second["source_id"])

        # Skip records that already have deterministic matches
        if (
            first_key in deterministic_records
            or second_key in deterministic_records
        ):
            continue

        # Both records must have the same postcode
        if not first["postcode"] or first["postcode"] != second["postcode"]:
            continue

        name_score = jaro_winkler(
            first["name_normalized"],
            second["name_normalized"]
        )

        # Candidate name similarity must be at least 0.85
        if name_score < 0.85:
            continue

        address_score = address_similarity(
            first["address"],
            second["address"]
        )

        purchase_score = purchase_similarity(
            first["purchase_pattern"],
            second["purchase_pattern"]
        )

        total_score = (
            0.5 * name_score
            + 0.3 * address_score
            + 0.2 * purchase_score
        )

        decision = match_decision(total_score)

        matches.append({
            "record_1": {
                "source_system": first["source_system"],
                "source_id": first["source_id"]
            },
            "record_2": {
                "source_system": second["source_system"],
                "source_id": second["source_id"]
            },
            "name_similarity": round(name_score, 3),
            "address_similarity": round(address_score, 3),
            "purchase_pattern_similarity": round(purchase_score, 3),
            "score": round(total_score, 3),
            "decision": decision
        })

    return matches


# Score = 0.5N + 0.3A + 0.2P
# Where:
""" - N = name similarity (Jaro-Winkler)
    - A = address similarity (Python SequenceMatcher  )
    - P = purchase-pattern similarity (Jaccard similarity)"""

"""
Score	
0.90–1.00  ->	Auto-merge recommendation
0.70–0.89  ->	Send for manual review
Below 0.70 ->   No action
"""

"""
Expected value
Name similarity	-> 0.956
Address similarity ->	1.000
Purchase similarity	-> 1.000
Final score	-> 0.978
Decision  ->  auto_merge
"""