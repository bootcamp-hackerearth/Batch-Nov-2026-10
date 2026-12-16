
import uuid
from datetime import datetime, timezone
from app.database import db


class Consent(db.Model):
    __tablename__ = "consent"

    consent_id = db.Column(
        db.String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )

    golden_id = db.Column(
        db.String(36),
        db.ForeignKey("golden_profile.golden_id"),
        nullable=False
    )

    purpose = db.Column(
        db.String(50),
        nullable=False
    )

    granted = db.Column(
        db.Boolean,
        nullable=False
    )

    source = db.Column(
        db.String(30),
        nullable=False
    )

    changed_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    def to_dict(self):
        return {
            "consent_id": self.consent_id,
            "golden_id": self.golden_id,
            "purpose": self.purpose,
            "granted": self.granted,
            "source": self.source,
            "changed_at": self.changed_at.isoformat() if self.changed_at else None
        }
