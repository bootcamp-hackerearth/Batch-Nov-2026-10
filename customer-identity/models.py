from dataclasses import dataclass, field
from datetime import datetime, date
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID


SOURCE_SYSTEMS = {"pos", "ecom", "loyalty"}
MATCH_RULES = {"email", "mobile", "probabilistic", "manual"}
CONSENT_PURPOSES = {"marketing_email", "marketing_sms", "marketing_whatsapp", "analytics"}
CONSENT_SOURCES = {"store", "web", "app", "call_centre"}
REVIEW_STATUSES = {"open", "merged", "kept_separate", "auto_closed"}




@dataclass
class SourceRecord:
    # Primary key: (source_system, source_id).
    source_system:str
    source_id:str
    mobile_norm: Optional[str] = None
    email_norm: Optional[str] = None
    email_verified: bool =False
    name_norm: Optional[str] = None
    postcode: Optional[str] = None
    loaded_at: datetime = field(default_factory=datetime.now)
    address_line: Optional[str] = None      # not in the TDD (assumption 1)
    date_of_birth: Optional[date] = None 

    def __post_init__(self):
        if self.source_system not in SOURCE_SYSTEMS:
            raise ValueError(f"source_system must be one of {sorted(SOURCE_SYSTEMS)}")
        if not self.source_id:
            raise ValueError("source_id is required")

    @property
    def key(self):
        return (self.source_system, self.source_id)

@dataclass
class IdentityLink:
    #Links source record to a golden profile
    # primary key: source_system, source_id


    golden_id: UUID  #FK to golden profile
    source_system:str
    source_id: str
    match_rule: str
    score: Decimal
    linked_at: datetime = field(default_factory=datetime.now)


    def __post_init__(self):
        if self.source_system not in SOURCE_SYSTEMS:
            raise ValueError(f"source_system must be one of {sorted(SOURCE_SYSTEMS)}")
        if self.match_rule not in MATCH_RULES:
            raise ValueError(f"match_rule must be one of {sorted(MATCH_RULES)}")
        self.score = Decimal(str(self.score)).quantize(Decimal("0.001"))
        if abs(self.score) > Decimal("9.999"):
            raise ValueError("score must fit NUMERIC(4,3)")

    @property
    def key(self):
        return (self.source_system, self.source_id)




@dataclass
class GoldenProfile:
    golden_id: UUID  #Primary key
    mobile: Optional[str]  #E.164
    email: Optional[str]
    name: str
    first_seen: date
    last_seen: date
    total_spend_12m: Decimal
    visits_12m: int
    favourite_category: str

    def __post_init__(self):
        self.total_spend_12m = Decimal(str(self.total_spend_12m)).quantize(Decimal("0.01"))
        if abs(self.total_spend_12m) >= Decimal("10000000000"):
            raise ValueError("total_spend_12m must fit NUMERIC(12,2)")
        if self.visits_12m < 0:
            raise ValueError("Visits_12m cannot be negetive")
        if self.first_seen > self.last_seen:
            raise ValueError("First_seen cannot be after last_seen")
        if self.mobile is not None and not self.mobile.startswith("+"):
            raise ValueError("Mobile must be in E.164 format (starts with + )")




@dataclass
class Consent:
    golden_id: UUID          # FK to golden_profile
    purpose: str
    granted: bool
    source: str
    changed_at: datetime

    def __post_init__(self):
        if self.purpose not in CONSENT_PURPOSES:
            raise ValueError(f"purposes must be one of {sorted(CONSENT_PURPOSES)}")
        if self.source not in CONSENT_SOURCES:
            raise ValueError(f"sources must be one of {sorted(CONSENT_SOURCES)}")


@dataclass
class Segment:
    segment_id: UUID   #primary key
    name: str
    rule_json: Dict[str, Any]
    owner: str
    last_refreshed: datetime
    member_count: int

    def __post_init__(self):
        if not self.name:
            raise ValueError("name is required")
        if not isinstance(self.rule_json, dict):
            raise ValueError("rule_json must be a dictionary")
        if self.member_count <0:
            raise ValueError("member_count cannot be negetive")


AUDIT_ACTIONS ={"merge", "unmerge"}

@dataclass
class MergeAudit:
    id: UUID      #primary key
    action: str
    golden_id: UUID
    source_refs: List[Dict[str, str]]
    performed_by: str
    performed_at: datetime

    def __post_init__(self):
        if self.action not in AUDIT_ACTIONS:
            raise ValueError(f"action must be one of {sorted(AUDIT_ACTIONS)}")
        if not self.source_refs:
            raise ValueError("source_refs cannot be empty")
        if not self.performed_by:
            raise ValueError("Performed_by is required")



REVIEW_STATUSES = {"open", "merged", "kept_separate", "auto_closed"}


@dataclass
class ReviewItem:
    # A probable match waiting for review. The TDD has no table for this.
    item_id: UUID
    record_a: Tuple[str, str]             # (source_system, source_id)
    record_b: Tuple[str, str]
    score: Decimal
    created_at: datetime
    status: str = "open"
    decided_by: Optional[str] = None
    decided_at: Optional[datetime] = None

    def __post_init__(self):
        if self.status not in REVIEW_STATUSES:
            raise ValueError(f"status must be one of {sorted(REVIEW_STATUSES)}")
        self.score = Decimal(str(self.score)).quantize(Decimal("0.001"))