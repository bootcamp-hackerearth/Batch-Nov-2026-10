import uuid
from datetime import datetime, timezone
from app.database import db


class MergeAudit(db.Model):
    __tablename__ = "merge_audit"

    id = db.Column(
        db.String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )

    action = db.Column(
        db.String(20),
        nullable=False
    )

    golden_id = db.Column(
        db.String(36),
        nullable=False
    )

    source_refs = db.Column(
        db.JSON,
        nullable=False
    )

    performed_by = db.Column(
        db.String(100),
        nullable=False
    )

    performed_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    def to_dict(self):
        return {
            "id": self.id,
            "action": self.action,
            "golden_id": self.golden_id,
            "source_refs": self.source_refs,
            "performed_by": self.performed_by,
            "performed_at": self.performed_at.isoformat()
        }