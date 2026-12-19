from flask import Blueprint, current_app, jsonify, request

from app.extensions import db
from app.models import Segment, new_uuid
from app.services.segment_rules import (
    validate_rule, count_members, sample_members, export_rows,
)
from app.utils.errors import ApiError
from app.utils.validators import validate_segment_data, validate_export_data

segments_bp = Blueprint("segments", __name__)


@segments_bp.route("/segments", methods=["POST"])
def create_segment():
    data = request.get_json(silent=True)
    if data is None:
        raise ApiError("request body must be valid JSON", 400)

    # first the simple checks (name, rule_json present), then the deep check of the recipe
    errors = validate_segment_data(data)
    if not errors:
        errors = validate_rule(data["rule_json"])
    if errors:
        raise ApiError("validation failed", 422, errors)

    rule = data["rule_json"]
    member_count = count_members(rule)
    samples = sample_members(rule)

    try:
        segment = Segment(
            name=data["name"].strip(),
            rule_json=rule,
            member_count=member_count,
            last_refreshed=db.func.now(),     # the group was just calculated
        )
        db.session.add(segment)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return jsonify({
        "segment_id": segment.segment_id,
        "member_count": member_count,
        "samples": samples,
    }), 201


@segments_bp.route("/segments/<segment_id>/export", methods=["POST"])
def export_segment(segment_id):
    # order of checks: 404 (no such segment), 400 (not JSON), 422 (bad channel), then the work
    segment = db.session.get(Segment, segment_id)
    if segment is None:
        raise ApiError("segment not found", 404)

    data = request.get_json(silent=True)
    if data is None:
        raise ApiError("request body must be valid JSON", 400)
    errors = validate_export_data(data)
    if errors:
        raise ApiError("validation failed", 422, errors)

    channel = data["channel"]
    members = count_members(segment.rule_json)         # everyone the recipe matches
    rows = export_rows(segment.rule_json, channel)     # only those who agreed on this channel

    if not rows:
        if members == 0:
            message = "segment has no members, nothing to export"
        else:
            message = f"no member of this segment has consent for marketing_{channel}"
        raise ApiError(message, 422, {
            "segment_members": members,
            "exportable": 0,
            "required_consent": f"marketing_{channel}",
        })

    # there is no real marketing platform in this project, so we stop at the rows and log them.
    export_id = new_uuid()
    current_app.logger.info(
        "export %s: segment %s, channel %s, %s rows", export_id, segment_id, channel, len(rows)
    )
    return jsonify({"export_id": export_id, "count": len(rows)}), 202


# note: thin API layer for segments
# POST /segments             -> check the recipe, count members, save it
# POST /segments/<id>/export -> list who may be contacted on one channel