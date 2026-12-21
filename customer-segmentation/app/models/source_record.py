from datetime import datetime, timezone
from app.database import db


class SourceRecord(db.Model):
    __tablename__ = "source_record"

    source_system = db.Column(db.String(30), primary_key=True)
    source_id = db.Column(db.String(100), primary_key=True)

    mobile_norm = db.Column(db.String(20), nullable=True)
    email_norm = db.Column(db.String(255), nullable=True)
    email_verified = db.Column(db.Boolean, nullable=False, default=False)
    name_norm = db.Column(db.String(255), nullable=True)
    postcode = db.Column(db.String(20), nullable=True)
    age = db.Column(db.Integer, nullable=True)

    loaded_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    def to_dict(self):
        return {
            "source_system": self.source_system,
            "source_id": self.source_id,
            "mobile_norm": self.mobile_norm,
            "email_norm": self.email_norm,
            "email_verified": self.email_verified,
            "name_norm": self.name_norm,
            "postcode": self.postcode,
            "age": self.age,
            "loaded_at": self.loaded_at.isoformat() if self.loaded_at else None
        }