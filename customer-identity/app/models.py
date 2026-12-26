import uuid
from sqlalchemy import CheckConstraint
from app.extensions import db


def new_uuid():
    return str(uuid.uuid4())

class SourceRecord(db.Model):
    __tablename__ = "source_record"

    # composite primary key: two columns together
    source_system = db.Column(db.String(20), primary_key=True)
    source_id = db.Column(db.String(100), primary_key=True)

    mobile_norm = db.Column(db.String(16), nullable=True, index=True)
    email_norm = db.Column(db.String(255), nullable=True, index=True)
    email_verified = db.Column(db.Boolean, nullable=False, default=False)
    name_norm = db.Column(db.String(150), nullable=True)
    postcode = db.Column(db.String(10), nullable=True, index=True)
    loaded_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now())

    __table_args__ = (
        CheckConstraint(
            "source_system IN ('pos', 'ecom', 'loyalty')",
            name="ck_source_system",
        ),
    )

    def __repr__(self):
        return f"<SourceRecord {self.source_system}:{self.source_id}>"


class GoldenProfile(db.Model):
    # one row per real customer
    __tablename__ = "golden_profile"

    golden_id = db.Column(db.String(36), primary_key=True, default=new_uuid)
    mobile = db.Column(db.String(16), nullable=True)
    email = db.Column(db.String(255), nullable=True)
    name = db.Column(db.String(150), nullable=True)
    first_seen = db.Column(db.Date, nullable=True)
    last_seen = db.Column(db.Date, nullable=True)
    total_spend_12m = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    visits_12m = db.Column(db.Integer, nullable=False, default=0)
    favourite_category = db.Column(db.String(100), nullable=True)
    

    # W5D4: age BAND only (never the date of birth). Used by rule R-07: under 18 = no marketing.
    age_band = db.Column(db.String(10), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "age_band IS NULL OR age_band IN ('under_18', '18_24', '25_34', '35_44', '45_54', '55_plus')",
            name="ck_golden_age_band",
        ),
    )

    def __repr__(self):
        return f"<GoldenProfile {self.golden_id}>"


    def __repr__(self):
        return f"<GoldenProfile {self.golden_id}>"


class IdentityLink(db.Model):
    __tablename__ = "identity_link"

    # FK #1: points to the golden profile
    golden_id = db.Column(
        db.String(36),
        db.ForeignKey("golden_profile.golden_id"),
        nullable=False,
    )

    # together are the primary key AND a foreign key to source_record
    source_system = db.Column(db.String(20), primary_key=True)
    source_id = db.Column(db.String(100), primary_key=True)

    match_rule = db.Column(db.String(20), nullable=False)
    score = db.Column(db.Numeric(4, 3), nullable=False)
    linked_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now())

    __table_args__ = (
        # FK #2: the pair must exist in source_record (two columns -> ForeignKeyConstraint)
        db.ForeignKeyConstraint(
            ["source_system", "source_id"],
            ["source_record.source_system", "source_record.source_id"],
            name="fk_identity_link_source",
        ),
        CheckConstraint(
            "match_rule IN ('email', 'mobile', 'probabilistic', 'manual')",
            name="ck_identity_link_rule",
        ),
        CheckConstraint("score >= 0 AND score <= 1", name="ck_identity_link_score"),
    )

    def __repr__(self):
        return f"<IdentityLink {self.source_system}:{self.source_id} -> {self.golden_id}>"


class Consent(db.Model):
    # notes: one row = one consent change (a history, not just the latest value)
    __tablename__ = "consent"

    consent_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    golden_id = db.Column(
        db.String(36),
        db.ForeignKey("golden_profile.golden_id"),
        nullable=False,
    )
    purpose = db.Column(db.String(30), nullable=False)
    granted = db.Column(db.Boolean, nullable=False)
    source = db.Column(db.String(20), nullable=False)
    changed_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now())

    __table_args__ = (
        CheckConstraint(
            "purpose IN ('marketing_email', 'marketing_sms', 'marketing_whatsapp', 'analytics')",
            name="ck_consent_purpose",
        ),
        CheckConstraint(
            "source IN ('store', 'web', 'app', 'call_centre')",
            name="ck_consent_source",
        ),
        db.Index("idx_consent_lookup", "golden_id", "purpose", "changed_at"),
    )

    def __repr__(self):
        return f"<Consent {self.golden_id} {self.purpose}={self.granted}>"


class Segment(db.Model):
    # notes: a saved "recipe" for a group of customers
    __tablename__ = "segment"

    segment_id = db.Column(db.String(36), primary_key=True, default=new_uuid)
    name = db.Column(db.String(150), nullable=False)
    # db.JSON lets me store a Python dict and get a dict back
    rule_json = db.Column(db.JSON, nullable=False)
    owner = db.Column(db.String(100), nullable=True)
    last_refreshed = db.Column(db.DateTime, nullable=True)
    member_count = db.Column(db.Integer, nullable=False, default=0)

    __table_args__ = (
        CheckConstraint("member_count >= 0", name="ck_segment_member_count"),
    )

    def __repr__(self):
        return f"<Segment {self.name}>"


class MergeAudit(db.Model):
    #the logbook - One row each time records are merged or unmerged.
    __tablename__ = "merge_audit"

    id = db.Column(db.String(36), primary_key=True, default=new_uuid)
    action = db.Column(db.String(10), nullable=False)
    golden_id = db.Column(db.String(36), nullable=False)
 
    source_refs = db.Column(db.JSON, nullable=False)
    performed_by = db.Column(db.String(100), nullable=False)
    performed_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now())

    __table_args__ = (
        CheckConstraint("action IN ('merge', 'unmerge')", name="ck_merge_audit_action"),
        db.Index("idx_merge_audit_golden", "golden_id"),
    )

    def __repr__(self):
        return f"<MergeAudit {self.action} {self.golden_id}>"


class ReviewQueue(db.Model):
    __tablename__ = "review_queue"

    review_id = db.Column(db.String(36), primary_key=True, default=new_uuid)
    source_system_a = db.Column(db.String(20), nullable=False)   # the new record
    source_id_a = db.Column(db.String(100), nullable=False)
    source_system_b = db.Column(db.String(20), nullable=False)   # the existing record
    source_id_b = db.Column(db.String(100), nullable=False)
    score = db.Column(db.Numeric(4, 3), nullable=False)
    status = db.Column(db.String(15), nullable=False, default="open")
    created_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now())
    decided_by = db.Column(db.String(100), nullable=True)
    decided_at = db.Column(db.DateTime, nullable=True)

    __table_args__ = (
        db.ForeignKeyConstraint(
            ["source_system_a", "source_id_a"],
            ["source_record.source_system", "source_record.source_id"],
            name="fk_review_record_a",
        ),
        db.ForeignKeyConstraint(
            ["source_system_b", "source_id_b"],
            ["source_record.source_system", "source_record.source_id"],
            name="fk_review_record_b",
        ),
        db.UniqueConstraint(
            "source_system_a", "source_id_a", "source_system_b", "source_id_b",
            name="uq_review_pair",
        ),
        CheckConstraint(
            "status IN ('open', 'merged', 'kept_separate', 'auto_closed')",
            name="ck_review_status",
        ),
        CheckConstraint("score >= 0 AND score <= 1", name="ck_review_score"),
        CheckConstraint(
            "NOT (source_system_a = source_system_b AND source_id_a = source_id_b)",
            name="ck_review_not_same",
        ),
        db.Index("idx_review_status", "status"),
    )

    def __repr__(self):
        return f"<ReviewQueue {self.review_id} {self.status}>"    
    

# one model = one table