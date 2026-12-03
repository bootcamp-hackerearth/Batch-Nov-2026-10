import operator
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from uuid import UUID, uuid4

from consent.consent import current_consent, is_old_enough
from models import CONSENT_PURPOSES, Consent, GoldenProfile, Segment

NUMERIC_FIELDS = {"total_spend_12m", "visits_12m"}
TEXT_FIELDS = {"favourite_category"}
ORDER_OPS = {">=", "<=", ">", "<"}
EQUAL_OPS = {"=", "!="}

OPERATORS = {
    ">=": operator.ge, "<=": operator.le, ">": operator.gt,
    "<": operator.lt, "=": operator.eq, "!=": operator.ne,
}

# R-05: sensitive attributes that must never be used in segment rules
SENSITIVE_FIELDS = {"health", "religion", "precise_location", "location",
                    "date_of_birth", "dob", "birth_date"}


class SensitiveAttributeError(ValueError):
    """R-05: a rule tried to use a sensitive attribute."""


def validate_rule(rule_json: Dict[str, Any]) -> None:
    if (not isinstance(rule_json, dict)
            or not isinstance(rule_json.get("all"), list)
            or not rule_json["all"]):
        raise ValueError('rule must look like {"all": [ ...conditions... ]}')

    for cond in rule_json["all"]:
        if not isinstance(cond, dict) or not {"field", "op", "value"} <= set(cond):
            raise ValueError("each condition needs field, op and value")
        field, op, value = cond["field"], cond["op"], cond["value"]

        if str(field).lower() in SENSITIVE_FIELDS:
            raise SensitiveAttributeError(
                f"sensitive attribute '{field}' cannot be used in segment rules (R-05)")

        if field.startswith("consent."):
            purpose = field[len("consent."):]
            if purpose not in CONSENT_PURPOSES:
                raise ValueError(f"unknown consent purpose: {purpose}")
            if op not in EQUAL_OPS or not isinstance(value, bool):
                raise ValueError("consent conditions need = or != and true/false")
        elif field in NUMERIC_FIELDS:
            if op not in ORDER_OPS | EQUAL_OPS:
                raise ValueError(f"operator '{op}' is not allowed")
            if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
                raise ValueError(f"{field} needs a number")
        elif field in TEXT_FIELDS:
            if op not in EQUAL_OPS or not isinstance(value, str):
                raise ValueError(f"{field} needs = or != and a text value")
        else:
            raise ValueError(f"field '{field}' is not allowed in segment rules")


def evaluate_rule(rule_json: Dict[str, Any], profile: GoldenProfile,
                  consent_flags: Dict[str, bool]) -> bool:
    for cond in rule_json["all"]:
        field, op, expected = cond["field"], cond["op"], cond["value"]

        if field.startswith("consent."):
            actual = consent_flags[field[len("consent."):]]
        else:
            actual = getattr(profile, field)

        if isinstance(actual, Decimal):
            expected = Decimal(str(expected))
        elif isinstance(actual, str):
            actual, expected = actual.casefold(), expected.casefold()

        if not OPERATORS[op](actual, expected):
            return False
    return True


def mask_name(name: str) -> str:
    return " ".join(word[0] + "****" for word in name.split())


@dataclass
class SegmentPreview:
    segment: Segment
    member_ids: List[UUID]
    samples: List[str]


def build_segment(
    name: str,
    rule_json: Dict[str, Any],
    owner: str,
    profiles: List[GoldenProfile],
    consent_history: List[Consent],
    now: datetime,
    birth_dates: Optional[Dict[UUID, date]] = None,
) -> SegmentPreview:
    validate_rule(rule_json)

    members = []
    for profile in profiles:
        if not is_old_enough(profile.golden_id, birth_dates or {}, now.date()):
            continue                                   # R-07
        flags = current_consent(consent_history, profile.golden_id)
        if evaluate_rule(rule_json, profile, flags):
            members.append(profile)

    segment = Segment(uuid4(), name, rule_json, owner, now, len(members))
    samples = [mask_name(p.name) for p in members[:5]]
    return SegmentPreview(segment, [p.golden_id for p in members], samples)