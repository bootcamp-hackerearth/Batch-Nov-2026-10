from datetime import datetime, timezone

from flask import request, jsonify

from app.api import api_bp
from app.api.customer import recalculate_profile
from app.api.ingest import create_golden_profile, create_identity_link
from app.database import db
from app.models import (
    GoldenProfile,
    IdentityLink,
    MergeAudit,
    ReviewQueue,
    SourceRecord
)


def _record_key(ref):
    return ref["source_system"], ref["source_id"]


def apply_merge(review, reviewer):
    """Link the new record to the existing record's golden profile.

    Adds the identity link, recalculates the golden profile and writes a
    'merge' row to merge_audit. Nothing is committed here; the caller commits.

    Returns (error_message, http_status), or (None, None) on success.
    """
    new_key = _record_key(review.pair["new_record"])
    existing_key = _record_key(review.pair["existing_record"])

    new_record = db.session.get(SourceRecord, new_key)
    existing_link = db.session.get(IdentityLink, existing_key)

    if new_record is None:
        return "New source record no longer exists", 422

    if existing_link is None:
        return "Existing record is not linked to a golden profile", 422

    golden_id = existing_link.golden_id
    profile = db.session.get(GoldenProfile, golden_id)

    if profile is None:
        return "Golden profile not found", 422

    new_link = db.session.get(IdentityLink, new_key)

    if new_link is not None and new_link.golden_id != golden_id:
        return "New record is already linked to another golden profile", 409

    if new_link is None:
        create_identity_link(
            new_record,
            profile,
            "probabilistic",
            review.score
        )
        db.session.flush()

    recalculate_profile(golden_id)

    db.session.add(MergeAudit(
        action="merge",
        golden_id=golden_id,
        source_refs=[
            {
                "source_system": new_key[0],
                "source_id": new_key[1]
            },
            {
                "source_system": existing_key[0],
                "source_id": existing_key[1]
            }
        ],
        performed_by=reviewer
    ))

    return None, None


def apply_keep_separate(review):
    """Make sure the new record becomes its own golden profile.

    Records sent to review have no identity link yet, so without this they
    would never appear in any profile or segment.
    """
    new_key = _record_key(review.pair["new_record"])
    new_record = db.session.get(SourceRecord, new_key)

    if new_record is None:
        return "New source record no longer exists", 422

    if db.session.get(IdentityLink, new_key) is not None:
        return None, None

    profile = create_golden_profile(new_record)
    create_identity_link(new_record, profile, "new_customer", 1.0)
    db.session.flush()
    recalculate_profile(profile.golden_id)

    return None, None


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

    reviewer = reviewer.strip()

    try:
        if decision == "merge":
            error, status_code = apply_merge(review, reviewer)
            review.status = "merged"
        else:
            error, status_code = apply_keep_separate(review)
            review.status = "kept_separate"

        if error:
            db.session.rollback()
            return jsonify({"error": error}), status_code

        review.decision = decision
        review.reviewer = reviewer
        review.decided_at = datetime.now(timezone.utc)

        db.session.commit()

    except Exception:
        db.session.rollback()
        return jsonify({
            "error": "Failed to save review decision"
        }), 500

    return jsonify({
        "status": review.status
    }), 200