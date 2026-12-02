"""Table models for RET-CP-04 (TDD section 13), as plain dataclasses."""
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from typing import Any
from uuid import UUID, uuid4


class SourceSystem(str, Enum):
    POS = "pos"
    ECOM = "ecom"
    LOYALTY = "loyalty"


class MatchRule(str, Enum):
    EMAIL = "email"
    MOBILE = "mobile"
    PROBABILISTIC = "probabilistic"
    MANUAL = "manual"


class ConsentPurpose(str, Enum):
    MARKETING_EMAIL = "marketing_email"
    MARKETING_SMS = "marketing_sms"
    MARKETING_WHATSAPP = "marketing_whatsapp"
    ANALYTICS = "analytics"


class ConsentSource(str, Enum):
    STORE = "store"
    WEB = "web"
    APP = "app"
    CALL_CENTRE = "call_centre"


class MergeAction(str, Enum):
    MERGE = "merge"
    UNMERGE = "unmerge"


@dataclass(kw_only=True)
class SourceRecord:
    """Raw record from one source. Primary key: (source_system, source_id)."""
    source_system: SourceSystem
    source_id: str
    mobile_norm: str | None = None      
    email_norm: str | None = None       
    email_verified: bool = False
    name_norm: str | None = None        
    postcode: str | None = None
    loaded_at: datetime = field(default_factory=datetime.utcnow)

    def __post_init__(self):
        self.source_system = SourceSystem(self.source_system)


@dataclass(kw_only=True)
class IdentityLink:
    """Links a source record to a golden profile. Primary key: (source_system, source_id)."""
    golden_id: UUID
    source_system: SourceSystem
    source_id: str
    match_rule: MatchRule
    score: float                        
    linked_at: datetime = field(default_factory=datetime.utcnow)

    def __post_init__(self):
        self.source_system = SourceSystem(self.source_system)
        self.match_rule = MatchRule(self.match_rule)
        if not 0.0 <= self.score <= 1.0:
            raise ValueError("score must be between 0 and 1")
        self.score = round(self.score, 3)


@dataclass(kw_only=True)
class GoldenProfile:
    """One row per real customer."""
    golden_id: UUID = field(default_factory=uuid4)
    mobile: str | None = None
    email: str | None = None
    name: str | None = None
    first_seen: date | None = None
    last_seen: date | None = None
    total_spend_12m: float = 0.0
    visits_12m: int = 0
    favourite_category: str | None = None


@dataclass(kw_only=True)
class Consent:
    """One consent change for one purpose (history, never overwritten)."""
    golden_id: UUID
    purpose: ConsentPurpose
    granted: bool
    source: ConsentSource
    changed_at: datetime = field(default_factory=datetime.utcnow)

    def __post_init__(self):
        self.purpose = ConsentPurpose(self.purpose)
        self.source = ConsentSource(self.source)


@dataclass(kw_only=True)
class Segment:
    """Segment definition and refresh state."""
    segment_id: UUID = field(default_factory=uuid4)
    name: str
    rule_json: dict[str, Any]
    owner: str
    last_refreshed: datetime | None = None
    member_count: int = 0


@dataclass(kw_only=True)
class MergeAudit:
    """History of every merge and unmerge."""
    id: UUID = field(default_factory=uuid4)
    action: MergeAction
    golden_id: UUID
    source_refs: list[dict[str, str]]  
    performed_by: str                   
    performed_at: datetime = field(default_factory=datetime.utcnow)

    def __post_init__(self):
        self.action = MergeAction(self.action)