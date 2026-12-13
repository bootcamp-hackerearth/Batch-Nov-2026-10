from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKeyConstraint, Index, UniqueConstraint, func

from api.extensions import db
from golden.recalc import Sale
from models import (Consent, GoldenProfile, IdentityLink, MergeAudit, ReviewItem,
                    Segment, SourceRecord)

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
    address_line = db.Column(db.String(200), nullable=True)        # optional, (assumption 1)
    date_of_birth = db.Column(db.Date, nullable=True)               # optional, see assumption 2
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
            address_line=record.address_line,
            date_of_birth=record.date_of_birth,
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
            address_line=self.address_line,
            date_of_birth=self.date_of_birth,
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
    
class ConsentModel(db.Model):
    """Consent history: one row per change, per purpose. Rows are never updated."""

    __tablename__ = "consent"

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)   # see assumption 1
    golden_id = db.Column(db.CHAR(36),
                          db.ForeignKey("golden_profile.golden_id", name="fk_consent_golden"),
                          nullable=False)
    purpose = db.Column(db.String(30), nullable=False)
    granted = db.Column(db.Boolean, nullable=False)
    source = db.Column(db.String(20), nullable=False)               # store, web, app, call_centre
    changed_at = db.Column(db.DateTime, nullable=False, server_default=func.now())

    __table_args__ = (
        CheckConstraint("purpose IN ('marketing_email', 'marketing_sms', "
                        "'marketing_whatsapp', 'analytics')",
                        name="ck_consent_purpose"),
        CheckConstraint("source IN ('store', 'web', 'app', 'call_centre')",
                        name="ck_consent_source"),
        # "what is the latest change for this customer and purpose" is the common question
        Index("ix_consent_lookup", "golden_id", "purpose", "changed_at"),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},
    )

    @classmethod
    def from_record(cls, change: Consent) -> "ConsentModel":
        """Turn a Sprint 1 Consent into a database row."""
        return cls(
            golden_id=str(change.golden_id),
            purpose=change.purpose,
            granted=change.granted,
            source=change.source,
            changed_at=change.changed_at,
        )

    def to_record(self) -> Consent:
        """Turn a database row back into a Sprint 1 Consent."""
        return Consent(
            golden_id=UUID(self.golden_id),
            purpose=self.purpose,
            granted=bool(self.granted),
            source=self.source,
            changed_at=self.changed_at,
        )

class SegmentModel(db.Model):
    """Segment definition. Primary key: segment_id."""

    __tablename__ = "segment"

    segment_id = db.Column(db.CHAR(36), primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    rule_json = db.Column(db.JSON, nullable=False)                  # the rule in F-07
    owner = db.Column(db.String(100), nullable=False)
    last_refreshed = db.Column(db.DateTime, nullable=False)
    member_count = db.Column(db.Integer, nullable=False, default=0, server_default="0")

    __table_args__ = (
        CheckConstraint("member_count >= 0", name="ck_segment_member_count"),
        CheckConstraint("JSON_TYPE(rule_json) = 'OBJECT'", name="ck_segment_rule_object"),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},
    )

    @classmethod
    def from_record(cls, segment: Segment) -> "SegmentModel":
        """Turn a Sprint 1 Segment into a database row."""
        return cls(
            segment_id=str(segment.segment_id),
            name=segment.name,
            rule_json=segment.rule_json,
            owner=segment.owner,
            last_refreshed=segment.last_refreshed,
            member_count=segment.member_count,
        )

    def to_record(self) -> Segment:
        """Turn a database row back into a Sprint 1 Segment."""
        return Segment(
            segment_id=UUID(self.segment_id),
            name=self.name,
            rule_json=self.rule_json,
            owner=self.owner,
            last_refreshed=self.last_refreshed,
            member_count=self.member_count,
        )

class MergeAuditModel(db.Model):
    """History of merges and unmerges. Primary key: id."""

    __tablename__ = "merge_audit"

    id = db.Column(db.CHAR(36), primary_key=True)
    action = db.Column(db.String(10), nullable=False)               # merge or unmerge
    golden_id = db.Column(db.CHAR(36), nullable=False)              # no foreign key, see above
    source_refs = db.Column(db.JSON, nullable=False)                # list of {source_system, source_id}
    performed_by = db.Column(db.String(100), nullable=False)        # "system" or a user id
    performed_at = db.Column(db.DateTime, nullable=False, server_default=func.now())

    __table_args__ = (
        CheckConstraint("action IN ('merge', 'unmerge')", name="ck_merge_audit_action"),
        CheckConstraint("JSON_TYPE(source_refs) = 'ARRAY' AND JSON_LENGTH(source_refs) > 0",
                        name="ck_merge_audit_refs"),
        Index("ix_merge_audit_golden", "golden_id"),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},
    )

    @classmethod
    def from_record(cls, audit: MergeAudit) -> "MergeAuditModel":
        """Turn a Sprint 1 MergeAudit into a database row."""
        return cls(
            id=str(audit.id),
            action=audit.action,
            golden_id=str(audit.golden_id),
            source_refs=audit.source_refs,
            performed_by=audit.performed_by,
            performed_at=audit.performed_at,
        )

    def to_record(self) -> MergeAudit:
        """Turn a database row back into a Sprint 1 MergeAudit."""
        return MergeAudit(
            id=UUID(self.id),
            action=self.action,
            golden_id=UUID(self.golden_id),
            source_refs=self.source_refs,
            performed_by=self.performed_by,
            performed_at=self.performed_at,
        )

class SaleModel(db.Model):
    """One purchase, linked to a source record. Not in the TDD."""

    __tablename__ = "sale"

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    source_system = db.Column(db.String(20), nullable=False)
    source_id = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(100), nullable=False)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    sold_at = db.Column(db.DateTime, nullable=False)

    __table_args__ = (
        CheckConstraint("amount >= 0", name="ck_sale_amount"),
        Index("ix_sale_source", "source_system", "source_id", "sold_at"),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},
    )

    @classmethod
    def from_record(cls, sale: Sale) -> "SaleModel":
        """Turn a Sprint 1 Sale into a database row."""
        return cls(
            source_system=sale.source_system,
            source_id=sale.source_id,
            category=sale.category,
            amount=sale.amount,
            sold_at=sale.sold_at,
        )

    def to_record(self) -> Sale:
        """Turn a database row back into a Sprint 1 Sale."""
        return Sale(
            source_system=self.source_system,
            source_id=self.source_id,
            category=self.category,
            amount=self.amount,
            sold_at=self.sold_at,
        )

class ReviewQueueModel(db.Model):
    """A probable match waiting for a human decision. Not in the TDD."""

    __tablename__ = "review_queue"

    item_id = db.Column(db.CHAR(36), primary_key=True)
    record_a_system = db.Column(db.String(20), nullable=False)
    record_a_id = db.Column(db.String(100), nullable=False)
    record_b_system = db.Column(db.String(20), nullable=False)
    record_b_id = db.Column(db.String(100), nullable=False)
    score = db.Column(db.Numeric(4, 3), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, server_default=func.now())
    status = db.Column(db.String(20), nullable=False, default="open", server_default="open")
    decided_by = db.Column(db.String(100), nullable=True)
    decided_at = db.Column(db.DateTime, nullable=True)

    __table_args__ = (
        ForeignKeyConstraint(["record_a_system", "record_a_id"],
                             ["source_record.source_system", "source_record.source_id"],
                             name="fk_review_record_a"),
        ForeignKeyConstraint(["record_b_system", "record_b_id"],
                             ["source_record.source_system", "source_record.source_id"],
                             name="fk_review_record_b"),
        CheckConstraint("status IN ('open', 'merged', 'kept_separate', 'auto_closed')",
                        name="ck_review_status"),
        CheckConstraint("score >= 0 AND score <= 1", name="ck_review_score"),
        CheckConstraint("(status = 'open' AND decided_at IS NULL) OR "
                        "(status <> 'open' AND decided_at IS NOT NULL)",
                        name="ck_review_decided"),
        UniqueConstraint("record_a_system", "record_a_id", "record_b_system", "record_b_id",
                         name="uq_review_pair"),
        Index("ix_review_status", "status"),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},
    )

    @classmethod
    def from_record(cls, item: ReviewItem) -> "ReviewQueueModel":
        """Turn a Sprint 1 ReviewItem into a database row."""
        return cls(
            item_id=str(item.item_id),
            record_a_system=item.record_a[0],
            record_a_id=item.record_a[1],
            record_b_system=item.record_b[0],
            record_b_id=item.record_b[1],
            score=item.score,
            created_at=item.created_at,
            status=item.status,
            decided_by=item.decided_by,
            decided_at=item.decided_at,
        )

    def to_record(self) -> ReviewItem:
        """Turn a database row back into a Sprint 1 ReviewItem."""
        return ReviewItem(
            item_id=UUID(self.item_id),
            record_a=(self.record_a_system, self.record_a_id),
            record_b=(self.record_b_system, self.record_b_id),
            score=self.score,
            created_at=self.created_at,
            status=self.status,
            decided_by=self.decided_by,
            decided_at=self.decided_at,
        )


class SegmentMemberModel(db.Model):
    """Who is in which segment. Not in the TDD. Primary key: (segment_id, golden_id)."""

    __tablename__ = "segment_member"

    segment_id = db.Column(db.CHAR(36),
                           db.ForeignKey("segment.segment_id", ondelete="CASCADE",
                                         name="fk_segment_member_segment"),
                           primary_key=True)
    golden_id = db.Column(db.CHAR(36),
                          db.ForeignKey("golden_profile.golden_id", ondelete="CASCADE",
                                        name="fk_segment_member_golden"),
                          primary_key=True)

    __table_args__ = (
        Index("ix_segment_member_golden", "golden_id"),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},
    )