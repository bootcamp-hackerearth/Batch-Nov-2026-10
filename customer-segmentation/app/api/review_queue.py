from datetime import datetime, timezone
from flask import request, jsonify
from app.api import api_bp
from app.database import db
from app.models import ReviewQueue


@api_bp.route("/review-queue", methods=["GET"])
def get_review_queue():
    reviews = ReviewQueue.query.filter_by(
        status="open"
    ).order_by(ReviewQueue.created_at.asc()).all()

    return jsonify([
        review.to_dict()
        for review in reviews
    ]), 200


@api_bp.route("/review-queue/<review_id>/decision", methods=["POST"])
def make_review_decision(review_id):
    review = db.session.get(ReviewQueue, review_id)

    if review is None:
        return jsonify({
            "error": "Review item not found"
        }), 404

    if review.status != "open":
        return jsonify({
            "error": "Review item has already been decided"
        }), 409

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Invalid JSON request body"
        }), 400

    decision = data.get("decision")
    reviewer = data.get("reviewer")

    if decision not in {"merge", "keep_separate"}:
        return jsonify({
            "error": "Decision must be merge or keep_separate"
        }), 400

    if not isinstance(reviewer, str) or not reviewer.strip():
        return jsonify({
            "error": "Reviewer is required"
        }), 400

    if decision == "merge":
        review.status = "merged"
    else:
        review.status = "kept_separate"

    review.decision = decision
    review.reviewer = reviewer.strip()
    review.decided_at = datetime.now(timezone.utc)

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({
            "error": "Failed to save review decision"
        }), 500

    return jsonify({
        "status": review.status
    }), 200