from dataclasses import dataclass, field
from datetime import datetime, timezone

VALID_SOURCES = {"pos", "ecom", "loyalty"}
VALID_RULES = {"email", "mobile", "probabilistic", "manual"}


def clean_name(name: str | None) -> str:
    if not name:
        return ""
    chars = [ch.upper() for ch in name if ch.isalnum() or ch.isspace()]
    return " ".join("".join(chars).split())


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

        self.mobile_norm = self.mobile_norm.strip() if self.mobile_norm else None
        self.email_norm = self.email_norm.strip().lower() if self.email_norm else None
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


if __name__ == "__main__":
    rec = SourceRecord(
        source_system="pos",
        source_id="POS-1001",
        mobile_norm="+919876543210",
        email_norm="  Ananya.Rao@Example.COM ",
        email_verified=True,
        name_norm="Ananya, Rao!",
        postcode="560001",
    )
    link = IdentityLink(
        golden_id="gp-001",
        source_system=rec.source_system,
        source_id=rec.source_id,
        match_rule="mobile",
        score=1.0,
    )
    print(rec)
    print(link)