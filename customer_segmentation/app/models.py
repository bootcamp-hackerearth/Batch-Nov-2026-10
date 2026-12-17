"""SQLAlchemy models. One class per MySQL table (TDD data section)."""
from __future__ import annotations

from sqlalchemy import CheckConstraint, ForeignKeyConstraint, UniqueConstraint

from app.extensions import db
from app.utils import utcnow

PURPOSES = ("marketing_email", "marketing_sms", "marketing_whatsapp", "analytics")
_PURPOSE_LIST = ", ".join(f"'{p}'" for p in PURPOSES)


def _iso(value):
    return value.isoformat(timespec="seconds") if value else None


class SourceRecord(db.Model):
    """Raw record from one source system (F-01)."""
    __tablename__ = "source_record"

    source_system = db.Column(db.String(20), primary_key=True)
    source_id = db.Column(db.String(64), primary_key=True)
    mobile_norm = db.Column(db.String(20), index=True)
    email_norm = db.Column(db.String(255), index=True)
    email_verified = db.Column(db.Boolean, nullable=False, default=False)
    mobile_verified = db.Column(db.Boolean, nullable=False, default=False)
    name_norm = db.Column(db.String(255), nullable=False, default="")
    postcode = db.Column(db.String(20), nullable=False, default="")
    # Extra columns (not in the TDD list) needed to compute golden_profile fields:
    spend = db.Column(db.Float, nullable=False, default=0.0)
    visits = db.Column(db.Integer, nullable=False, default=0)
    category = db.Column(db.String(100))
    age_band = db.Column(db.String(10))
    loaded_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    __table_args__ = (
        CheckConstraint("source_system IN ('pos', 'ecommerce', 'loyalty')", name="source_system_valid"),
        CheckConstraint("spend >= 0", name="spend_non_negative"),
        CheckConstraint("visits >= 0", name="visits_non_negative"),
    )


class GoldenProfile(db.Model):
    """One row per real customer (F-05)."""
    __tablename__ = "golden_profile"

    golden_id = db.Column(db.String(12), primary_key=True)
    mobile = db.Column(db.String(20))
    email = db.Column(db.String(255))
    name = db.Column(db.String(255), nullable=False, default="")
    first_seen = db.Column(db.DateTime, nullable=False, default=utcnow)
    last_seen = db.Column(db.DateTime, nullable=False, default=utcnow)
    total_spend_12m = db.Column(db.Float, nullable=False, default=0.0)
    visits_12m = db.Column(db.Integer, nullable=False, default=0)
    favourite_category = db.Column(db.String(100))
    age_band = db.Column(db.String(10))

    __table_args__ = (
        CheckConstraint("total_spend_12m >= 0", name="spend_non_negative"),
        CheckConstraint("visits_12m >= 0", name="visits_non_negative"),
    )

    def to_dict(self) -> dict:
        return {
            "golden_id": self.golden_id, "name": self.name, "mobile": self.mobile,
            "email": self.email, "first_seen": _iso(self.first_seen),
            "last_seen": _iso(self.last_seen), "total_spend_12m": self.total_spend_12m,
            "visits_12m": self.visits_12m, "favourite_category": self.favourite_category,
            "age_band": self.age_band,
        }


class IdentityLink(db.Model):
    """Which source record belongs to which golden profile (F-04)."""
    __tablename__ = "identity_link"

    source_system = db.Column(db.String(20), primary_key=True)
    source_id = db.Column(db.String(64), primary_key=True)
    golden_id = db.Column(db.String(12), db.ForeignKey("golden_profile.golden_id"),
                          nullable=False, index=True)
    match_rule = db.Column(db.String(30), nullable=False)
    score = db.Column(db.Float, nullable=False, default=1.0)
    linked_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    __table_args__ = (
        ForeignKeyConstraint(["source_system", "source_id"],
                             ["source_record.source_system", "source_record.source_id"]),
        CheckConstraint("score BETWEEN 0 AND 1", name="score_range"),
    )


class Consent(db.Model):
    """Consent history. Rows are only ever added; the latest row per purpose wins (F-06)."""
    __tablename__ = "consent"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    golden_id = db.Column(db.String(12), db.ForeignKey("golden_profile.golden_id"),
                          nullable=False, index=True)
    purpose = db.Column(db.String(30), nullable=False)
    granted = db.Column(db.Boolean, nullable=False)
    source = db.Column(db.String(30), nullable=False, default="api")
    changed_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    __table_args__ = (
        CheckConstraint(f"purpose IN ({_PURPOSE_LIST})", name="purpose_valid"),
    )


class Segment(db.Model):
    """Segment definition (F-07). rule_json is a list of {field, op, value}."""
    __tablename__ = "segment"

    segment_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(120), nullable=False, unique=True)
    rule_json = db.Column(db.JSON, nullable=False)
    owner = db.Column(db.String(60), nullable=False, default="analyst")
    last_refreshed = db.Column(db.DateTime)
    member_count = db.Column(db.Integer, nullable=False, default=0)

    __table_args__ = (
        CheckConstraint("member_count >= 0", name="member_count_non_negative"),
    )

    def to_dict(self) -> dict:
        return {
            "segment_id": self.segment_id, "name": self.name, "rules": self.rule_json,
            "owner": self.owner, "last_refreshed": _iso(self.last_refreshed),
            "member_count": self.member_count,
        }


class MergeAudit(db.Model):
    """Merge / unmerge history (F-04)."""
    __tablename__ = "merge_audit"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    action = db.Column(db.String(10), nullable=False)
    golden_id = db.Column(db.String(12), nullable=False)      # no FK: merged-away ids must stay logged
    source_refs = db.Column(db.JSON, nullable=False)
    performed_by = db.Column(db.String(60), nullable=False, default="system")
    performed_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    __table_args__ = (
        CheckConstraint("action IN ('create', 'merge', 'unmerge')", name="action_valid"),
    )


class ReviewItem(db.Model):
    """Probable match waiting for a human decision (F-03). Extra table: see README."""
    __tablename__ = "review_item"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    a_system = db.Column(db.String(20), nullable=False)
    a_id = db.Column(db.String(64), nullable=False)
    b_system = db.Column(db.String(20), nullable=False)
    b_id = db.Column(db.String(64), nullable=False)
    score = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(10), nullable=False, default="pending")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    decided_at = db.Column(db.DateTime)

    __table_args__ = (
        ForeignKeyConstraint(["a_system", "a_id"],
                             ["source_record.source_system", "source_record.source_id"]),
        ForeignKeyConstraint(["b_system", "b_id"],
                             ["source_record.source_system", "source_record.source_id"]),
        UniqueConstraint("a_system", "a_id", "b_system", "b_id"),
        CheckConstraint("status IN ('pending', 'accepted', 'rejected', 'closed')", name="status_valid"),
        CheckConstraint("score BETWEEN 0 AND 1", name="score_range"),
    )
