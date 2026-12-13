from flask import Blueprint, jsonify, request

from api.clock import now_ist
from api.services.export_service import export_members
from api.services.segment_service import create_segment

segment_bp = Blueprint("segments", __name__, url_prefix="/api/v1")


def _json_body() -> dict:
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else {}


@segment_bp.post("/segments")
def create_segment_route():
    body = _json_body()
    result = create_segment(body.get("name"), body.get("rule_json"),
                            body.get("owner", "api_user"), now_ist())
    return jsonify(result), 201


@segment_bp.post("/segments/<segment_id>/export")
def export_route(segment_id):
    result = export_members(segment_id, _json_body().get("channel"))
    return jsonify(result), 202