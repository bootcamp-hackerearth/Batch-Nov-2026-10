from flask import Blueprint, jsonify, request

from api.clock import now_ist
from api.errors import UnprocessableError
from api.services.export_service import export_members
from api.services.segment_query import list_segments
from api.services.segment_service import create_segment

segment_bp = Blueprint("segments", __name__, url_prefix="/api/v1")


def _json_body() -> dict:
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else {}


def _whole_number(name: str, default: int, low: int, high: int) -> int:
    raw = request.args.get(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError:
        raise UnprocessableError(f"{name} must be a whole number")
    if not low <= value <= high:
        raise UnprocessableError(f"{name} must be between {low} and {high}")
    return value


@segment_bp.get("/segments")
def list_segments_route():
    limit = _whole_number("limit", 50, 1, 200)
    offset = _whole_number("offset", 0, 0, 1_000_000)
    return jsonify(list_segments(limit, offset)), 200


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