from sqlalchemy import CheckConstraint, Index, func

from api.extensions import db
from models import SourceRecord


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
            loaded_at=self.loaded_at,
        )