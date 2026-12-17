from flask import Blueprint, jsonify

from api.routes._helpers import json_body
from app.extensions import db
from app.models import Segment
from api.services.identity_service import all_of
from api.services.segment_service import (create_segment, export_segment, get_segment,
                                          refresh)

bp = Blueprint("segments", __name__)


@bp.post("/segments")
def new_segment():
    body = json_body()
    seg = create_segment(body.get("name"), body.get("rules"), body.get("owner"))
    db.session.commit()
    return jsonify(seg.to_dict()), 201


@bp.get("/segments")
def list_segments():
    items = sorted(all_of(Segment), key=lambda s: s.segment_id)
    return jsonify(count=len(items), items=[s.to_dict() for s in items])


@bp.post("/segments/<int:segment_id>/refresh")
def refresh_segment(segment_id):
    seg = get_segment(segment_id)
    refresh(seg)
    db.session.commit()
    return jsonify(seg.to_dict())


@bp.post("/segments/<int:segment_id>/export")
def export(segment_id):
    result = export_segment(segment_id, json_body().get("channel"))
    return jsonify(result)
