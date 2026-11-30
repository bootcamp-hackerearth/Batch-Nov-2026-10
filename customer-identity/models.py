from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Optional
from uuid import UUID


SOURCE_SYSTEMS = {"pos", "ecom", "loyalty"}
MATCH_RULES = {"email", "mobile", "probabilistic", "manual"}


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