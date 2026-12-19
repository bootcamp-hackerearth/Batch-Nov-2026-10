from flask import Blueprint, jsonify, request

from app.extensions import db
from app.models import GoldenProfile
from app.services.merge import unmerge_record
from app.utils.errors import ApiError
from app.utils.validators import validate_unmerge_data


golden_bp = Blueprint("golden", __name__)


@golden_bp.route("/golden/<golden_id>/unmerge", methods=["POST"])
def unmerge(golden_id):
    # 404 first: does this profile exist at all
    if db.session.get(GoldenProfile, golden_id) is None:
        raise ApiError("golden profile not found", 404)

    data = request.get_json(silent=True)
    if data is None:
        raise ApiError("request body must be valid JSON", 400)
    errors = validate_unmerge_data(data)
    if errors:
        raise ApiError("validation failed", 422, errors)

    try:
        new_golden_id = unmerge_record(
            golden_id,
            data["source_system"],
            data["source_id"].strip(),
            data["reason"].strip(),
            data.get("performed_by", "system").strip(),
        )        
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return jsonify({"new_golden_id": new_golden_id}), 200


# note: thin API layer for golden profiles
# POST /golden/<golden_id>/unmerge -> split one source record out of a profile