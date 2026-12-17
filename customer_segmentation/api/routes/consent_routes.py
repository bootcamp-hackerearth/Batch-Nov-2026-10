from flask import Blueprint, jsonify

from api.routes._helpers import json_body
from app.extensions import db
from consent.consent import set_flags

bp = Blueprint("consent", __name__)


@bp.put("/consent/<golden_id>")
def change_consent(golden_id):
    """Body example: {"marketing_email": true, "marketing_sms": false}"""
    flags = set_flags(golden_id, json_body())
    db.session.commit()
    return jsonify(golden_id=golden_id, consent=flags)
