"""F-07 segment rules. Pure functions: validate a rule list and test a profile against it."""
from __future__ import annotations

from app.exceptions import UnprocessableError
from ingest.normalise import AGE_BAND_MIN

PURPOSES = ("marketing_email", "marketing_sms", "marketing_whatsapp", "analytics")
CHANNELS = ("email", "sms", "whatsapp")
NUMERIC_FIELDS = ("total_spend_12m", "visits_12m")
TEXT_FIELDS = ("favourite_category", "age_band")
OPS = {
    "=": lambda a, b: a == b, "!=": lambda a, b: a != b,
    ">=": lambda a, b: a >= b, "<=": lambda a, b: a <= b,
    ">": lambda a, b: a > b, "<": lambda a, b: a < b,
}


def _is_number(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def validate_rules(rules) -> list[dict]:
    """Return a clean copy of the rules or raise UnprocessableError (HTTP 422)."""
    if not isinstance(rules, list) or not rules:
        raise UnprocessableError("rules must be a non-empty list")
    clean = []
    for i, r in enumerate(rules, 1):
        if not isinstance(r, dict) or not {"field", "op", "value"} <= set(r):
            raise UnprocessableError(f"rule {i}: needs field, op and value")
        field, op, value = r["field"], r["op"], r["value"]
        if op not in OPS:
            raise UnprocessableError(f"rule {i}: operator must be one of {' '.join(OPS)}")
        if field in NUMERIC_FIELDS:
            if not _is_number(value):
                raise UnprocessableError(f"rule {i}: {field} needs a number")
        elif field in TEXT_FIELDS:
            if not isinstance(value, str) or op not in ("=", "!="):
                raise UnprocessableError(f"rule {i}: {field} needs a text value with = or !=")
        elif isinstance(field, str) and field.startswith("consent.") and field[8:] in PURPOSES:
            if not isinstance(value, bool) or op not in ("=", "!="):
                raise UnprocessableError(f"rule {i}: {field} needs true or false with = or !=")
        else:
            allowed = ", ".join(NUMERIC_FIELDS + TEXT_FIELDS + tuple(f"consent.{p}" for p in PURPOSES))
            raise UnprocessableError(f"rule {i}: unknown field '{field}'. Use: {allowed}")
        clean.append({"field": field, "op": op, "value": value})
    return clean


def rule_matches(profile, consent_flags: dict, rules: list[dict]) -> bool:
    """All rules must pass (AND)."""
    for r in rules:
        if r["field"].startswith("consent."):
            actual = consent_flags.get(r["field"][8:], False)
        else:
            actual = getattr(profile, r["field"], None)
        if actual is None:
            return False
        if not OPS[r["op"]](actual, r["value"]):
            return False
    return True


def marketing_eligible(age_band: str | None, min_age: int = 18) -> bool:
    """R-07: under-18s (and unknown age) are never marketed to."""
    lowest = AGE_BAND_MIN.get(age_band or "")
    return lowest is not None and lowest >= min_age
