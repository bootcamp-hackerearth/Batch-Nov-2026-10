from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Any
from uuid import uuid4

VALID_SOURCES = {"pos", "ecom", "loyalty"}
VALID_RULES = {"email", "mobile", "probabilistic", "manual"}
VALID_PURPOSES = {"marketing_email", "marketing_sms", "marketing_whatsapp", "analytics"}
VALID_CONSENT_SOURCES = {"store", "web", "app", "call_centre"}
VALID_AUDIT_ACTIONS = {"merge", "unmerge"}


def clean_name(name: str | None) -> str:
    if not name:
        return ""
    chars = [ch.upper() for ch in name if ch.isalnum() or ch.isspace()]
    return " ".join("".join(chars).split())


# --- Day 4 (W1D4) ---
@dataclass
class SourceRecord:
    source_system: str
    source_id: str
    mobile_norm: str | None = None
    email_norm: str | None = None
    email_verified: bool = False
    name_norm: str = ""
    postcode: str = ""
    loaded_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def __post_init__(self) -> None:
        self.source_system = self.source_system.strip().lower()
        if self.source_system not in VALID_SOURCES:
            raise ValueError(f"Invalid source_system: {self.source_system}")

        self.source_id = self.source_id.strip()
        if not self.source_id:
            raise ValueError("source_id cannot be empty")

        self.mobile_norm = (self.mobile_norm.strip() or None) if self.mobile_norm else None
        self.email_norm = (self.email_norm.strip().lower() or None) if self.email_norm else None
        self.name_norm = clean_name(self.name_norm)
        self.postcode = self.postcode.strip()

    @property
    def primary_key(self) -> tuple[str, str]:
        return (self.source_system, self.source_id)


@dataclass
class IdentityLink:
    golden_id: str
    source_system: str
    source_id: str
    match_rule: str
    score: float
    linked_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def __post_init__(self) -> None:
        self.golden_id = str(self.golden_id).strip()
        self.source_system = self.source_system.strip().lower()
        self.source_id = self.source_id.strip()
        self.match_rule = self.match_rule.strip().lower()

        if not self.golden_id:
            raise ValueError("golden_id cannot be empty")
        if self.source_system not in VALID_SOURCES:
            raise ValueError(f"Invalid source_system: {self.source_system}")
        if not self.source_id:
            raise ValueError("source_id cannot be empty")
        if self.match_rule not in VALID_RULES:
            raise ValueError(f"Invalid match_rule: {self.match_rule}")
        if not (0.0 <= float(self.score) <= 1.0):
            raise ValueError("score must be between 0.0 and 1.0")

        self.score = round(float(self.score), 3)

    @property
    def primary_key(self) -> tuple[str, str]:
        return (self.source_system, self.source_id)


# --- Day 5 (W1D5) ---
@dataclass
class GoldenProfile:
    golden_id: str = field(default_factory=lambda: str(uuid4()))
    mobile: str | None = None
    email: str | None = None
    name: str = ""
    first_seen: date | None = None
    last_seen: date | None = None
    total_spend_12m: float = 0.0
    visits_12m: int = 0
    favourite_category: str | None = None

    def __post_init__(self) -> None:
        self.golden_id = str(self.golden_id).strip()
        if not self.golden_id:
            raise ValueError("golden_id cannot be empty")

        self.mobile = (self.mobile.strip() or None) if self.mobile else None
        self.email = (self.email.strip().lower() or None) if self.email else None
        self.name = clean_name(self.name)
        self.favourite_category = (
            (self.favourite_category.strip() or None) if self.favourite_category else None
        )

        if self.first_seen and self.last_seen and self.last_seen < self.first_seen:
            raise ValueError("last_seen cannot be earlier than first_seen")
        if float(self.total_spend_12m) < 0:
            raise ValueError("total_spend_12m cannot be negative")
        if int(self.visits_12m) < 0:
            raise ValueError("visits_12m cannot be negative")

        self.total_spend_12m = round(float(self.total_spend_12m), 2)
        self.visits_12m = int(self.visits_12m)


@dataclass
class Consent:
    golden_id: str
    purpose: str
    granted: bool
    source: str
    changed_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def __post_init__(self) -> None:
        self.golden_id = str(self.golden_id).strip()
        self.purpose = self.purpose.strip().lower()
        self.source = self.source.strip().lower()

        if not self.golden_id:
            raise ValueError("golden_id cannot be empty")
        if self.purpose not in VALID_PURPOSES:
            raise ValueError(f"Invalid purpose: {self.purpose}")
        if not isinstance(self.granted, bool):
            raise ValueError("granted must be a boolean")
        if self.source not in VALID_CONSENT_SOURCES:
            raise ValueError(f"Invalid consent source: {self.source}")


# --- Day 6 (W2D1) ---
@dataclass
class Segment:
    """Segment definition and membership metadata (table: segment)."""

    segment_id: str = field(default_factory=lambda: str(uuid4()))
    name: str = ""
    rule_json: dict[str, Any] = field(default_factory=dict)
    owner: str = ""
    last_refreshed: datetime | None = None
    member_count: int = 0

    def __post_init__(self) -> None:
        self.segment_id = str(self.segment_id).strip()
        self.name = self.name.strip()
        self.owner = self.owner.strip()

        if not self.segment_id:
            raise ValueError("segment_id cannot be empty")
        if not self.name:
            raise ValueError("segment name cannot be empty")
        if not isinstance(self.rule_json, dict) or not self.rule_json:
            raise ValueError("rule_json must be a non-empty dictionary")
        if not self.owner:
            raise ValueError("owner cannot be empty")
        if int(self.member_count) < 0:
            raise ValueError("member_count cannot be negative")

        self.member_count = int(self.member_count)


# --- Day 7 (W2D2) ---
@dataclass
class MergeAudit:
    """Merge and unmerge history record (table: merge_audit)."""

    id: str = field(default_factory=lambda: str(uuid4()))
    action: str = "merge"
    golden_id: str = ""
    source_refs: list[dict[str, str]] = field(default_factory=list)
    performed_by: str = "system"
    performed_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def __post_init__(self) -> None:
        self.id = str(self.id).strip()
        self.action = self.action.strip().lower()
        self.golden_id = str(self.golden_id).strip()
        self.performed_by = self.performed_by.strip()

        if not self.id:
            raise ValueError("id cannot be empty")
        if self.action not in VALID_AUDIT_ACTIONS:
            raise ValueError(f"Invalid action: {self.action}")
        if not self.golden_id:
            raise ValueError("golden_id cannot be empty")
        if not isinstance(self.source_refs, list) or not self.source_refs:
            raise ValueError("source_refs must be a non-empty list")
        if not self.performed_by:
            raise ValueError("performed_by cannot be empty")


def summarise_consents(consents: list[Consent]) -> dict[str, bool]:
    ordered = sorted(consents, key=lambda c: c.changed_at)
    return {c.purpose: c.granted for c in ordered}