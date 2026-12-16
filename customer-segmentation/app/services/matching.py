
import re
from difflib import SequenceMatcher


AUTO_MATCH_THRESHOLD = 0.90
REVIEW_MATCH_THRESHOLD = 0.70
MIN_NAME_SIMILARITY = 0.85


def normalize_mobile(mobile: str | None) -> str | None:
    if not mobile:
        return None

    digits = re.sub(r"\D", "", mobile)

    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]

    if len(digits) != 10:
        return None

    return digits


def normalize_email(email: str | None) -> str | None:
    if not email:
        return None

    return email.strip().lower()


def normalize_name(name: str | None) -> str:
    if not name:
        return ""

    return " ".join(name.lower().strip().split())


def similarity(value1: str | None, value2: str | None) -> float:
    if not value1 or not value2:
        return 0.0

    return SequenceMatcher(
        None,
        value1.lower().strip(),
        value2.lower().strip()
    ).ratio()


def calculate_spend_similarity(
    spend1: float | None,
    spend2: float | None
) -> float:
    if spend1 is None or spend2 is None:
        return 0.0

    highest = max(abs(spend1), abs(spend2))

    if highest == 0:
        return 1.0

    return 1 - (abs(spend1 - spend2) / highest)


def deterministic_match(record1: dict, record2: dict) -> bool:
    mobile1 = normalize_mobile(record1.get("mobile"))
    mobile2 = normalize_mobile(record2.get("mobile"))

    if mobile1 and mobile1 == mobile2:
        return True

    email1 = normalize_email(record1.get("email"))
    email2 = normalize_email(record2.get("email"))

    verified1 = record1.get("email_verified", False)
    verified2 = record2.get("email_verified", False)

    if email1 and email1 == email2 and verified1 and verified2:
        return True

    return False


def probabilistic_match(
    record1: dict,
    record2: dict
) -> dict:
    has_candidate = (
        (
            normalize_mobile(record1.get("mobile"))
            and normalize_mobile(record1.get("mobile"))
            == normalize_mobile(record2.get("mobile"))
        )
        or (
            normalize_email(record1.get("email"))
            and normalize_email(record1.get("email"))
            == normalize_email(record2.get("email"))
        )
        or (
            record1.get("postcode")
            and record1.get("postcode") == record2.get("postcode")
        )
    )

    if not has_candidate:
        return {
            "score": 0.0,
            "status": "no_match",
            "name_similarity": 0.0
        }
    name_score = similarity(
        normalize_name(record1.get("name")),
        normalize_name(record2.get("name"))
    )

    if name_score < MIN_NAME_SIMILARITY:
        return {
            "score": 0.0,
            "status": "no_match",
            "name_similarity": name_score
        }

    address_score = (
        1.0
        if record1.get("postcode")
        and record1.get("postcode") == record2.get("postcode")
        else 0.0
    )

    spend_score = calculate_spend_similarity(
        record1.get("total_spend_12m"),
        record2.get("total_spend_12m")
    )

    score = (
        0.5 * name_score
        + 0.3 * address_score
        + 0.2 * spend_score
    )

    score = round(score, 3)

    if score >= AUTO_MATCH_THRESHOLD:
        status = "auto_merge"
    elif score >= REVIEW_MATCH_THRESHOLD:
        status = "review"
    else:
        status = "no_match"

    return {
        "score": score,
        "status": status,
        "name_similarity": round(name_score, 3)
    }


def match_records(record1: dict, record2: dict) -> dict:
    if deterministic_match(record1, record2):
        return {
            "score": 1.0,
            "status": "auto_merge",
            "match_rule": "deterministic"
        }

    result = probabilistic_match(record1, record2)

    return {
        **result,
        "match_rule": "probabilistic"
    }
