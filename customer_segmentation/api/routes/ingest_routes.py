from flask import Blueprint, jsonify

from api.routes._helpers import json_body
from app.exceptions import BadRequestError
from app.extensions import db
from api.services.identity_service import run_matching
from api.services.ingest_service import SOURCES, ingest_batch

bp = Blueprint("ingest", __name__)


@bp.post("/ingest/<source>")
def ingest(source):
    """Load a batch of source records, then link them to golden profiles."""
    if source not in SOURCES:
        raise BadRequestError(f"Unknown source '{source}'. Use: {', '.join(SOURCES)}")
    records = json_body().get("records")
    if not isinstance(records, list):
        raise BadRequestError("'records' must be a list")
    loaded, errors = ingest_batch(source, records)
    match = run_matching()
    db.session.commit()
    return jsonify(source=source, loaded=loaded, skipped=len(errors), errors=errors, match=match), 201
