from flask import Blueprint, jsonify, request

from api.clock import now_ist
from api.services.unmerge_service import unmerge

golden_bp = Blueprint("golden", __name__, url_prefix="/api/v1")


@golden_bp.post("/golden/<golden_id>/unmerge")
def unmerge_route(golden_id):
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        body = {}
    new_id = unmerge(golden_id, body.get("source_system"), body.get("source_id"),
                     now_ist(), "api_user")
    return jsonify({"new_golden_id": new_id}), 200