import uuid
from datetime import datetime, timezone
from app.database import db


class ReviewQueue(db.Model):
    __tablename__ = "review_queue"

    id = db.Column(
        db.String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )

    pair = db.Column(
        db.JSON,
        nullable=False
    )

    score = db.Column(
        db.Numeric(4, 3),
        nullable=False
    )

    fields = db.Column(
        db.JSON,
        nullable=False
    )

    status = db.Column(
        db.String(30),
        nullable=False,
        default="open"
    )

    decision = db.Column(
        db.String(30),
        nullable=True
    )

    reviewer = db.Column(
        db.String(100),
        nullable=True
    )

    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    decided_at = db.Column(
        db.DateTime,
        nullable=True
    )

    def to_dict(self):
        return {
            "id": self.id,
            "pair": self.pair,
            "score": float(self.score),
            "fields": self.fields,
            "status": self.status
        }