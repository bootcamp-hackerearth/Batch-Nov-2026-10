from flask import Blueprint, jsonify

from api.routes._helpers import json_body
from app.exceptions import UnprocessableError
from app.extensions import db
from api.services.identity_service import decide_review, pending_reviews

bp = Blueprint("review", __name__)


@bp.get("/review-queue")
def review_queue():
    items = pending_reviews()
    return jsonify(count=len(items), items=items)


@bp.post("/review-queue/<int:item_id>/decision")
def decision(item_id):
    value = json_body().get("decision")
    if value not in ("accept", "reject"):
        raise UnprocessableError("decision must be 'accept' or 'reject'")
    result = decide_review(item_id, value)
    db.session.commit()
    return jsonify(result)
