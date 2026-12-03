"""Segment rule builder, sensitive-attribute guard, and masked preview (F-07, R-05, R-07)."""

import sys
from pathlib import Path
from typing import Any

_PROJECT_DIR = Path(__file__).resolve().parent.parent
if str(_PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(_PROJECT_DIR))

from consent.consent import is_under_18
from models import GoldenProfile

SENSITIVE_ATTRIBUTES = {
    "health",
    "religion",
    "precise_location",
    "dob",
    "date_of_birth",
}
ALLOWED_PROFILE_FIELDS = {
    "total_spend_12m",
    "visits_12m",
    "favourite_category",
    "first_seen",
    "last_seen",
    "age_band",
}
ALLOWED_CONSENT_FIELDS = {
    "consent.marketing_email",
    "consent.marketing_sms",
    "consent.marketing_whatsapp",
    "consent.analytics",
}


class SensitiveAttributeError(ValueError):
    """Raised when a segment rule references a forbidden sensitive attribute (R-05)."""


def mask_name(name: str) -> str:
    """Mask customer name for F-07 segment builder sample preview."""
    if not name:
        return "***"
    parts = name.split()
    return " ".join(p[0] + "*" * max(len(p) - 1, 2) for p in parts)


def _compare(actual: Any, op: str, target: Any) -> bool:
    if op in {"=", "=="}:
        return actual == target
    if op == "!=":
        return actual != target
    if actual is None:
        return False
    if op == ">=":
        return actual >= target
    if op == "<=":
        return actual <= target
    if op == ">":
        return actual > target
    if op == "<":
        return actual < target
    if op == "in":
        return actual in target
    raise ValueError(f"Unsupported operator: {op}")


class SegmentRule:
    """Callable segment rule evaluator using Python dunder methods (W3D2)."""

    def __init__(self, rule_json: dict[str, Any]) -> None:
        if not isinstance(rule_json, dict) or "conditions" not in rule_json:
            raise ValueError("rule_json must contain a 'conditions' list")
        self.logic = str(rule_json.get("logic", "AND")).strip().upper()
        if self.logic not in {"AND", "OR"}:
            raise ValueError("logic must be 'AND' or 'OR'")

        self.conditions: list[dict[str, Any]] = rule_json["conditions"]
        if not self.conditions:
            raise ValueError("conditions cannot be empty")
        self._validate_conditions()

    def _validate_conditions(self) -> None:
        for cond in self.conditions:
            field_name = str(cond.get("field", "")).strip()
            if field_name.lower() in SENSITIVE_ATTRIBUTES:
                raise SensitiveAttributeError(
                    f"Sensitive attribute '{field_name}' cannot be used in segment rules (R-05)"
                )
            if field_name not in ALLOWED_PROFILE_FIELDS and field_name not in ALLOWED_CONSENT_FIELDS:
                raise ValueError(f"Unknown or disallowed segment field: {field_name}")

    def __len__(self) -> int:
        return len(self.conditions)

    def __repr__(self) -> str:
        return f"SegmentRule(logic={self.logic!r}, conditions={len(self)})"

    def __and__(self, other: "SegmentRule") -> "SegmentRule":
        return SegmentRule(
            {"logic": "AND", "conditions": self.conditions + other.conditions}
        )

    def __call__(
        self,
        profile: GoldenProfile,
        consent_flags: dict[str, bool],
        age_bands: dict[str, str] | None = None,
        ages: dict[str, int] | None = None,
    ) -> bool:
        """Evaluate whether a profile belongs to this segment (excluding under-18s, R-07)."""
        if is_under_18(profile.golden_id, age_bands=age_bands, ages=ages):
            return False

        results: list[bool] = []
        for cond in self.conditions:
            field_name = cond["field"].strip()
            op = cond.get("op", "=").strip()
            target = cond.get("value")

            if field_name.startswith("consent."):
                purpose = field_name.split(".", 1)[1]
                actual = consent_flags.get(purpose, False)
            elif field_name == "age_band":
                actual = (age_bands or {}).get(profile.golden_id)
            else:
                actual = getattr(profile, field_name)

            results.append(_compare(actual, op, target))

        return all(results) if self.logic == "AND" else any(results)


def preview_segment(
    rule_json: dict[str, Any],
    profiles: list[GoldenProfile],
    consents_by_profile: dict[str, dict[str, bool]],
    age_bands: dict[str, str] | None = None,
    ages: dict[str, int] | None = None,
) -> tuple[int, list[dict[str, Any]]]:
    """Return (member_count, up to 5 masked sample profiles) before saving (F-07)."""
    evaluator = SegmentRule(rule_json)
    matched = [
        p
        for p in profiles
        if evaluator(
            p,
            consents_by_profile.get(p.golden_id, {}),
            age_bands=age_bands,
            ages=ages,
        )
    ]
    samples = [
        {
            "golden_id": p.golden_id,
            "name_masked": mask_name(p.name),
            "total_spend_12m": p.total_spend_12m,
            "favourite_category": p.favourite_category,
        }
        for p in matched[:5]
    ]
    return len(matched), samples