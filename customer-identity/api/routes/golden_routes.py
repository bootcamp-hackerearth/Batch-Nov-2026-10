from flask import Blueprint, jsonify, request

from api.clock import now_ist
from api.errors import UnprocessableError
from api.services.golden_service import list_golden_profiles
from api.services.unmerge_service import unmerge

golden_bp = Blueprint("golden", __name__, url_prefix="/api/v1")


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


@golden_bp.get("/golden")
def list_golden():
    limit = _whole_number("limit", 50, 1, 200)
    offset = _whole_number("offset", 0, 0, 1_000_000)
    min_records = _whole_number("min_records", 1, 1, 100)
    return jsonify(list_golden_profiles(limit, offset, min_records)), 200


@golden_bp.post("/golden/<golden_id>/unmerge")
def unmerge_route(golden_id):
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        body = {}
    new_id = unmerge(golden_id, body.get("source_system"), body.get("source_id"),
                     now_ist(), "api_user")
    return jsonify({"new_golden_id": new_id}), 200