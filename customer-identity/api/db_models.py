from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKeyConstraint, Index, func

from api.extensions import db
from models import GoldenProfile, IdentityLink, SourceRecord


class SourceRecordModel(db.Model):
    """Raw record from one source system. Primary key: (source_system, source_id)."""

    __tablename__ = "source_record"

    source_system = db.Column(db.String(20), primary_key=True)     # pos, ecom or loyalty
    source_id = db.Column(db.String(100), primary_key=True)        # id in the source system
    mobile_norm = db.Column(db.String(16), nullable=True)          # E.164 or null
    email_norm = db.Column(db.String(254), nullable=True)          # lower case or null
    email_verified = db.Column(db.Boolean, nullable=False, default=False, server_default="0")
    name_norm = db.Column(db.String(200), nullable=True)           # upper case, punctuation removed
    postcode = db.Column(db.String(20), nullable=True)
    loaded_at = db.Column(db.DateTime, nullable=False, server_default=func.now())

    __table_args__ = (
        CheckConstraint("source_system IN ('pos', 'ecom', 'loyalty')",
                        name="ck_source_record_system"),
        CheckConstraint("mobile_norm IS NULL OR mobile_norm REGEXP '^[+][0-9]{10,15}$'",
                        name="ck_source_record_mobile"),
        CheckConstraint("email_norm IS NULL OR "
                        "CAST(email_norm AS BINARY) = CAST(LOWER(email_norm) AS BINARY)",
                        name="ck_source_record_email_lower"),
        CheckConstraint("name_norm IS NULL OR "
                        "CAST(name_norm AS BINARY) = CAST(UPPER(name_norm) AS BINARY)",
                        name="ck_source_record_name_upper"),
        # matching looks records up by these, so index them
        Index("ix_source_record_mobile", "mobile_norm"),
        Index("ix_source_record_email", "email_norm"),
        Index("ix_source_record_postcode", "postcode"),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},
    )

    @classmethod
    def from_record(cls, record: SourceRecord) -> "SourceRecordModel":
        """Turn a Sprint 1 SourceRecord into a database row."""
        return cls(
            source_system=record.source_system,
            source_id=record.source_id,
            mobile_norm=record.mobile_norm,
            email_norm=record.email_norm,
            email_verified=record.email_verified,
            name_norm=record.name_norm,
            postcode=record.postcode,
            loaded_at=record.loaded_at,
        )

    def to_record(self) -> SourceRecord:
        """Turn a database row back into a Sprint 1 SourceRecord."""
        return SourceRecord(
            source_system=self.source_system,
            source_id=self.source_id,
            mobile_norm=self.mobile_norm,
            email_norm=self.email_norm,
            email_verified=bool(self.email_verified),
            name_norm=self.name_norm,
            postcode=self.postcode,
            loaded_at=self.loaded_at,
        )

class GoldenProfileModel(db.Model):
    """One row per real customer. Primary key: golden_id."""

    __tablename__ = "golden_profile"

    golden_id = db.Column(db.CHAR(36), primary_key=True)
    mobile = db.Column(db.String(16), nullable=True)              # E.164 or null
    email = db.Column(db.String(254), nullable=True)
    name = db.Column(db.String(200), nullable=False)
    first_seen = db.Column(db.Date, nullable=False)
    last_seen = db.Column(db.Date, nullable=False)
    total_spend_12m = db.Column(db.Numeric(12, 2), nullable=False, default=0, server_default="0")
    visits_12m = db.Column(db.Integer, nullable=False, default=0, server_default="0")
    favourite_category = db.Column(db.String(100), nullable=False)

    __table_args__ = (
        CheckConstraint("mobile IS NULL OR mobile REGEXP '^[+][0-9]{10,15}$'",
                        name="ck_golden_profile_mobile"),
        CheckConstraint("visits_12m >= 0", name="ck_golden_profile_visits"),
        CheckConstraint("first_seen <= last_seen", name="ck_golden_profile_dates"),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},
    )

    @classmethod
    def from_record(cls, profile: GoldenProfile) -> "GoldenProfileModel":
        """Turn a Sprint 1 GoldenProfile into a database row."""
        return cls(
            golden_id=str(profile.golden_id),
            mobile=profile.mobile,
            email=profile.email,
            name=profile.name,
            first_seen=profile.first_seen,
            last_seen=profile.last_seen,
            total_spend_12m=profile.total_spend_12m,
            visits_12m=profile.visits_12m,
            favourite_category=profile.favourite_category,
        )

    def to_record(self) -> GoldenProfile:
        """Turn a database row back into a Sprint 1 GoldenProfile."""
        return GoldenProfile(
            golden_id=UUID(self.golden_id),
            mobile=self.mobile,
            email=self.email,
            name=self.name,
            first_seen=self.first_seen,
            last_seen=self.last_seen,
            total_spend_12m=self.total_spend_12m,
            visits_12m=self.visits_12m,
            favourite_category=self.favourite_category,
        )

class IdentityLinkModel(db.Model):
    """Which source record belongs to which golden profile.
    Primary key: (source_system, source_id)."""

    __tablename__ = "identity_link"

    golden_id = db.Column(db.CHAR(36),
                          db.ForeignKey("golden_profile.golden_id", name="fk_identity_link_golden"),
                          nullable=False)
    source_system = db.Column(db.String(20), primary_key=True)
    source_id = db.Column(db.String(100), primary_key=True)
    match_rule = db.Column(db.String(20), nullable=False)          # email, mobile, probabilistic, manual
    score = db.Column(db.Numeric(4, 3), nullable=False)
    linked_at = db.Column(db.DateTime, nullable=False, server_default=func.now())

    __table_args__ = (
        ForeignKeyConstraint(["source_system", "source_id"],
                             ["source_record.source_system", "source_record.source_id"],
                             name="fk_identity_link_source"),
        CheckConstraint("match_rule IN ('email', 'mobile', 'probabilistic', 'manual')",
                        name="ck_identity_link_rule"),
        CheckConstraint("score >= 0 AND score <= 1", name="ck_identity_link_score"),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},
    )

    @classmethod
    def from_record(cls, link: IdentityLink) -> "IdentityLinkModel":
        """Turn a Sprint 1 IdentityLink into a database row."""
        return cls(
            golden_id=str(link.golden_id),
            source_system=link.source_system,
            source_id=link.source_id,
            match_rule=link.match_rule,
            score=link.score,
            linked_at=link.linked_at,
        )

    def to_record(self) -> IdentityLink:
        """Turn a database row back into a Sprint 1 IdentityLink."""
        return IdentityLink(
            golden_id=UUID(self.golden_id),
            source_system=self.source_system,
            source_id=self.source_id,
            match_rule=self.match_rule,
            score=self.score,
            linked_at=self.linked_at,
        )