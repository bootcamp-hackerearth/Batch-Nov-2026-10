import uuid
from datetime import datetime, timezone
from app.database import db


class Segment(db.Model):
    __tablename__ = "segment"

    segment_id = db.Column(
        db.String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )

    name = db.Column(db.String(150), nullable=False)
    rule_json = db.Column(db.JSON, nullable=False)
    owner = db.Column(db.String(100), nullable=False)
    last_refreshed = db.Column(db.DateTime, nullable=True)
    member_count = db.Column(db.Integer, nullable=False, default=0)

    def to_dict(self):
        return {
            "segment_id": self.segment_id,
            "name": self.name,
            "rule_json": self.rule_json,
            "owner": self.owner,
            "last_refreshed": (
                self.last_refreshed.isoformat()
                if self.last_refreshed else None
            ),
            "member_count": self.member_count
        }


class SegmentExport(db.Model):
    __tablename__ = "segment_export"

    export_id = db.Column(
        db.String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )

    segment_id = db.Column(
        db.String(36),
        db.ForeignKey("segment.segment_id"),
        nullable=False
    )

    channel = db.Column(db.String(20), nullable=False)
    count = db.Column(db.Integer, nullable=False)
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )