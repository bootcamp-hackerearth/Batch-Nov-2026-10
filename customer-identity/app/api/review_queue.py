from flask import Blueprint, jsonify, request
from sqlalchemy import and_, select
from sqlalchemy.orm import aliased

from app.extensions import db
from app.models import ReviewQueue, SourceRecord
from app.services.merge import merge_review_pair
from app.utils.errors import ApiError
from app.utils.validators import validate_decision_data

review_bp = Blueprint("review_queue", __name__)

COMPARE_FIELDS = ("name_norm", "postcode", "mobile_norm", "email_norm")


@review_bp.route("/review-queue", methods=["GET"])
def list_review_queue():
    # two "copies" of source_record: one for the new record, one for the existing one
    new_rec = aliased(SourceRecord)
    old_rec = aliased(SourceRecord)

    query = (
        select(ReviewQueue, new_rec, old_rec)
        .join(new_rec, and_(
            new_rec.source_system == ReviewQueue.source_system_a,
            new_rec.source_id == ReviewQueue.source_id_a,
        ))
        .join(old_rec, and_(
            old_rec.source_system == ReviewQueue.source_system_b,
            old_rec.source_id == ReviewQueue.source_id_b,
        ))
        .where(ReviewQueue.status == "open")
        .order_by(ReviewQueue.score.desc(), ReviewQueue.created_at)
    )

    items = []
    for review, new_row, old_row in db.session.execute(query).all():
        items.append({
            "id": review.review_id,
            "pair": {
                "new": {"source_system": new_row.source_system, "source_id": new_row.source_id},
                "existing": {"source_system": old_row.source_system, "source_id": old_row.source_id},
            },
            "score": float(review.score),
            "fields": {
                name: {"new": getattr(new_row, name), "existing": getattr(old_row, name)}
                for name in COMPARE_FIELDS
            },
            "created_at": review.created_at.isoformat() if review.created_at else None,
        })
    return jsonify(items), 200


@review_bp.route("/review-queue/<review_id>/decision", methods=["POST"])
def decide_review(review_id):
    # with_for_update() locks the row in MySQL, so two reviewers can't decide it at once

    review = db.session.execute(
        select(ReviewQueue).where(ReviewQueue.review_id == review_id).with_for_update()
    ).scalar_one_or_none()
    if review is None:
        raise ApiError("review item not found", 404)

    data = request.get_json(silent=True)
    if data is None:
        raise ApiError("request body must be valid JSON", 400)
    errors = validate_decision_data(data)
    if errors:
        raise ApiError("validation failed", 422, errors)

    if review.status != "open":
        raise ApiError("this review item is already decided", 409)

    try:
        if data["decision"] == "merge":
            merge_review_pair(review, data["reviewer"])
            review.status = "merged"
        else:
            review.status = "kept_separate"
        review.decided_by = data["reviewer"]
        review.decided_at = db.func.now()

        # ONE commit: merge, audit row and status change are saved together or not at all
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return jsonify({"status": review.status}), 200



# note: thin API layer for the review tray
# GET  /review-queue               -> list items waiting for a decision
# POST /review-queue/<id>/decision -> accept (merge) or reject (keep separate)