from flask import Blueprint, jsonify, request

from api.clock import now_ist
from api.services.review_service import decide_item, list_open_items

review_bp = Blueprint("review", __name__, url_prefix="/api/v1")


@review_bp.get("/review-queue")
def get_review_queue():
    return jsonify(list_open_items()), 200


@review_bp.post("/review-queue/<item_id>/decision")
def post_decision(item_id):
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        body = {}
    status = decide_item(item_id, body.get("decision"), body.get("reviewer"), now_ist())
    return jsonify({"status": status}), 200