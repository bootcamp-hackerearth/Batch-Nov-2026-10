import uuid
from datetime import date
from app.database import db
from sqlalchemy import Integer


class GoldenProfile(db.Model):
    __tablename__ = "golden_profile"

    golden_id = db.Column(
        db.String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )

    mobile = db.Column(db.String(20), nullable=True)
    email = db.Column(db.String(255), nullable=True)
    name = db.Column(db.String(255), nullable=True)
    age = db.Column(Integer, nullable=True)
    first_seen = db.Column(db.Date, nullable=True)
    last_seen = db.Column(db.Date, nullable=True)

    total_spend_12m = db.Column(
        db.Numeric(12, 2),
        nullable=True,
        default=0
    )

    visits_12m = db.Column(
        db.Integer,
        nullable=True,
        default=0
    )

    favourite_category = db.Column(
        db.String(100),
        nullable=True
    )

    def to_dict(self):
        return {
            "golden_id": self.golden_id,
            "mobile": self.mobile,
            "email": self.email,
            "name": self.name,
            "age": self.age,
            "first_seen": self.first_seen.isoformat() if self.first_seen else None,
            "last_seen": self.last_seen.isoformat() if self.last_seen else None,
            "total_spend_12m": str(self.total_spend_12m) if self.total_spend_12m is not None else None,
            "visits_12m": self.visits_12m,
            "favourite_category": self.favourite_category
        }
