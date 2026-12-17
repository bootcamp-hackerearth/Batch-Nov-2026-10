from flask import Blueprint, jsonify

from api.routes._helpers import json_body
from app.exceptions import NotFoundError, UnprocessableError
from app.extensions import db
from app.models import GoldenProfile, IdentityLink
from api.services.identity_service import all_of
from consent.consent import current_flags
from golden.unmerge import unmerge

bp = Blueprint("golden", __name__)


@bp.get("/golden")
def list_profiles():
    profiles = sorted(all_of(GoldenProfile), key=lambda p: p.golden_id)
    return jsonify(count=len(profiles), items=[p.to_dict() for p in profiles])


@bp.get("/golden/<golden_id>")
def get_profile(golden_id):
    profile = db.session.get(GoldenProfile, golden_id)
    if profile is None:
        raise NotFoundError(f"Unknown golden_id: {golden_id}")
    sources = [{"source_system": l.source_system, "source_id": l.source_id,
                "match_rule": l.match_rule, "score": l.score}
               for l in all_of(IdentityLink) if l.golden_id == golden_id]
    return jsonify(**profile.to_dict(), sources=sources, consent=current_flags(golden_id))


@bp.post("/golden/<golden_id>/unmerge")
def unmerge_profile(golden_id):
    body = json_body()
    system, sid = body.get("source_system"), body.get("source_id")
    if not isinstance(system, str) or not isinstance(sid, str) or not system or not sid:
        raise UnprocessableError("source_system and source_id are required")
    result = unmerge(golden_id, system, sid)
    db.session.commit()
    return jsonify(result)
