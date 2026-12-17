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

# one model = one table