from sqlalchemy import CheckConstraint
from app.extensions import db


class SourceRecord(db.Model):
    __tablename__ = "source_record"

    # composite primary key: two columns both marked primary_key=True
    source_system = db.Column(db.String(20), primary_key=True)
    source_id = db.Column(db.String(100), primary_key=True)

    mobile_norm = db.Column(db.String(16), nullable=True, index=True)
    email_norm = db.Column(db.String(255), nullable=True, index=True)
    email_verified = db.Column(db.Boolean, nullable=False, default=False)
    name_norm = db.Column(db.String(150), nullable=True)
    postcode = db.Column(db.String(10), nullable=True, index=True)

    # server_default = the database fills in the current time itself
    loaded_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now())

    # only pos / ecom / loyalty allowed
    __table_args__ = (
        CheckConstraint(
            "source_system IN ('pos', 'ecom', 'loyalty')",
            name="ck_source_system",
        ),
    )

    def __repr__(self):
        return f"<SourceRecord {self.source_system}:{self.source_id}>"


# model - a class that represents one table
# One object of this class = one row in source_record