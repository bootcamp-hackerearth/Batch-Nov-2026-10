import json
from datetime import timedelta
from decimal import Decimal

from api.clock import now_ist
from api.db_models import ConsentModel, IdentityLinkModel, SaleModel, SegmentMemberModel
from api.extensions import db


def ingest(client, source, rows):
    """Send rows to POST /api/v1/ingest/{source} as NDJSON. Returns the response."""
    body = "\n".join(json.dumps(row) for row in rows)
    response = client.post(f"/api/v1/ingest/{source}", data=body,
                           content_type="application/x-ndjson")
    db.session.commit()          # ends our transaction so the next read is fresh
    return response


def link_of(source_system, source_id):
    """The identity_link row of one source record."""
    return db.session.get(IdentityLinkModel, (source_system, source_id))


def golden_id_of(source_system, source_id):
    """The golden_id a source record is linked to."""
    return link_of(source_system, source_id).golden_id


def add_sales(source_system, source_id, items):
    """Save sales for a source record. items = [(category, amount), ...]."""
    when = now_ist() - timedelta(days=5)
    for category, amount in items:
        db.session.add(SaleModel(source_system=source_system, source_id=source_id,
                                 category=category, amount=Decimal(str(amount)),
                                 sold_at=when))
    db.session.commit()


def create_segment(client, rule, name="Test segment"):
    """Create a segment through the API and return its segment_id."""
    response = client.post("/api/v1/segments", json={"name": name, "rule_json": rule})
    db.session.commit()
    return response.get_json()["segment_id"]


def member_ids(segment_id):
    """The golden_ids saved as members of a segment."""
    rows = SegmentMemberModel.query.filter_by(segment_id=segment_id).all()
    return {row.golden_id for row in rows}


def add_consents_directly(golden_ids, purpose, granted=True, source="web"):
    """Insert consent rows straight into the database (skips the API and its side effects)."""
    now = now_ist()
    db.session.add_all([ConsentModel(golden_id=golden_id, purpose=purpose, granted=granted,
                                     source=source, changed_at=now)
                        for golden_id in golden_ids])
    db.session.commit()