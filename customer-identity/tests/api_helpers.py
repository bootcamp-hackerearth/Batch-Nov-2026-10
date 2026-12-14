import json
from datetime import timedelta
from decimal import Decimal

from api.clock import now_ist
from api.db_models import IdentityLinkModel, SaleModel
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


def add_sales(source_system, source_id, items):
    """Save sales for a source record. items = [(category, amount), ...]."""
    when = now_ist() - timedelta(days=5)
    for category, amount in items:
        db.session.add(SaleModel(source_system=source_system, source_id=source_id,
                                 category=category, amount=Decimal(str(amount)),
                                 sold_at=when))
    db.session.commit()