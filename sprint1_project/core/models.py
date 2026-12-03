"""Domain classes - one per table in the TDD."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import NamedTuple

from core import config
from core.normalise import Normaliser


class RecordKey(NamedTuple):
    """Identifies one source record. A namedtuple, so it is hashable and works as a dict key."""
    system: str
    id: str

    def __str__(self) -> str:
        return f"{self.system}:{self.id}"

    @classmethod
    def parse(cls, text: str) -> "RecordKey":
        system, _, sid = text.partition(":")
        return cls(system, sid)


@dataclass
class SourceRecord:                      # raw record from one source
    source_system: str
    source_id: str
    mobile_norm: str | None
    email_norm: str | None
    email_verified: bool
    name_norm: str
    postcode: str
    loaded_at: str
    attrs: dict = field(default_factory=dict)    # spend, visits, category, age_band ...

    @property
    def key(self) -> RecordKey:
        return RecordKey(self.source_system, self.source_id)

    def __str__(self) -> str:
        return f"{self.key} ({self.name_norm})"


@dataclass
class IdentityLink:                      # which source record belongs to which golden profile
    golden_id: str
    source_system: str
    source_id: str
    match_rule: str
    score: float
    linked_at: str

    @property
    def key(self) -> RecordKey:
        return RecordKey(self.source_system, self.source_id)


@dataclass
class GoldenProfile:                     # one row per real customer
    golden_id: str
    mobile: str
    email: str
    name: str
    first_seen: str
    last_seen: str
    total_spend_12m: float = 0.0
    visits_12m: int = 0
    favourite_category: str = ""
    age_band: str = ""

    @property
    def marketing_eligible(self) -> bool:
        """R-07: under-18s (and unknown age) are never marketed to."""
        min_age = Normaliser.AGE_BAND_MIN.get(self.age_band)
        return min_age is not None and min_age >= config.MIN_MARKETING_AGE

    def __str__(self) -> str:
        return f"{self.golden_id} {self.name}"

    def __lt__(self, other: object):
        if not isinstance(other, GoldenProfile):
            return NotImplemented
        return self.golden_id < other.golden_id


@dataclass
class Consent:                           # append-only consent history
    golden_id: str
    purpose: str
    granted: bool
    source: str
    changed_at: str


@dataclass
class Segment:
    segment_id: str
    name: str
    rule_json: str
    owner: str
    last_refreshed: str
    member_count: int

    def __len__(self) -> int:
        return self.member_count

    def __str__(self) -> str:
        return f"{self.segment_id} {self.name}"


@dataclass
class MergeAudit:
    id: int
    action: str
    golden_id: str
    source_refs: list
    performed_by: str
    performed_at: str


@dataclass
class ReviewItem:                        # an uncertain match waiting for a human
    a: RecordKey
    b: RecordKey
    score: float
    status: str = "pending"
    created_at: str = ""

    @property
    def pair(self) -> tuple[RecordKey, RecordKey]:
        return (self.a, self.b)

    @property
    def is_pending(self) -> bool:
        return self.status == "pending"

    def to_dict(self) -> dict:
        return {"a": str(self.a), "b": str(self.b), "score": self.score,
                "status": self.status, "created_at": self.created_at}

    @classmethod
    def from_dict(cls, d: dict) -> "ReviewItem":
        return cls(RecordKey.parse(d["a"]), RecordKey.parse(d["b"]), d["score"],
                   d["status"], d["created_at"])
