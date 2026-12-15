
from datetime import datetime, timezone
from sqlalchemy import ForeignKeyConstraint
from app.database import db


class IdentityLink(db.Model):
    __tablename__ = "identity_link"

    golden_id = db.Column(
        db.String(36),
        db.ForeignKey("golden_profile.golden_id"),
        nullable=False
    )

    source_system = db.Column(
        db.String(30),
        primary_key=True
    )

    source_id = db.Column(
        db.String(100),
        primary_key=True
    )

    match_rule = db.Column(
        db.String(30),
        nullable=False
    )

    score = db.Column(
        db.Numeric(4, 3),
        nullable=False
    )

    linked_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["source_system", "source_id"],
            ["source_record.source_system", "source_record.source_id"]
        ),
    )

    def to_dict(self):
        return {
            "golden_id": self.golden_id,
            "source_system": self.source_system,
            "source_id": self.source_id,
            "match_rule": self.match_rule,
            "score": float(self.score),
            "linked_at": self.linked_at.isoformat() if self.linked_at else None
        }
