from flask import Blueprint, jsonify, request
from sqlalchemy import func, select

from app.extensions import db
from app.models import Consent, GoldenProfile
from app.utils.errors import ApiError
from app.utils.validators import ALLOWED_PURPOSES, validate_consent_data

consent_bp = Blueprint("consent", __name__)


def current_consent(golden_id):
    # "latest slip for each purpose" using GROUP BY

    latest_ids = (
        select(func.max(Consent.consent_id))
        .where(Consent.golden_id == golden_id)
        .group_by(Consent.purpose)
    )
    rows = db.session.scalars(
        select(Consent).where(Consent.consent_id.in_(latest_ids))
    ).all()

    # start with None = "never recorded", then fill in what we know
    result = {purpose: None for purpose in ALLOWED_PURPOSES}
    for row in rows:
        result[row.purpose] = row.granted
    return result


@consent_bp.route("/consent/<golden_id>", methods=["PUT"])
def change_consent(golden_id):
    # TDD: 404 unknown profile, 422 unknown purpose
    if db.session.get(GoldenProfile, golden_id) is None:
        raise ApiError("golden profile not found", 404)

    data = request.get_json(silent=True)
    if data is None:
        raise ApiError("request body must be valid JSON", 400)
    errors = validate_consent_data(data)
    if errors:
        raise ApiError("validation failed", 422, errors)

    try:
        # add a new row, so the timestamp and source of every change
        db.session.add(Consent(
            golden_id=golden_id,
            purpose=data["purpose"],
            granted=data["granted"],
            source=data["source"],
        ))
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return jsonify({"consent": current_consent(golden_id)}), 200


# note: thin API layer for consent
# PUT /consent/<golden_id> -> record a permission change (a new row, history is kept)