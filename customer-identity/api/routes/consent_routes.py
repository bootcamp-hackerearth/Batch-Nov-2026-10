from flask import Blueprint, jsonify, request

from api.clock import now_ist
from api.services.consent_service import change_consent

consent_bp = Blueprint("consent", __name__, url_prefix="/api/v1")


@consent_bp.put("/consent/<golden_id>")
def put_consent(golden_id):
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        body = {}
    flags = change_consent(golden_id, body.get("purpose"), body.get("granted"),
                           body.get("source"), now_ist())
    return jsonify({"consent": flags}), 200