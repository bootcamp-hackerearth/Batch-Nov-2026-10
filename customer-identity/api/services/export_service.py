import os
from uuid import UUID

from flask import current_app

from api.db_models import SegmentMemberModel, SegmentModel
from api.errors import NotFoundError, UnprocessableError
from api.extensions import db
from api.services.store import load_consent_history, parse_uuid
from segments.export import CHANNELS, export_segment, write_export_csv


def export_members(segment_id: str, channel) -> dict:
    """Export a segment's consent-checked members. Returns {export_id, count}."""
    segment_uuid = parse_uuid(segment_id)
    if segment_uuid is None or db.session.get(SegmentModel, str(segment_uuid)) is None:
        raise NotFoundError("segment not found")                                 # 404
    if not isinstance(channel, str) or channel not in CHANNELS:
        raise UnprocessableError(f"channel must be one of {sorted(CHANNELS)}")   # 422

    rows = SegmentMemberModel.query.filter_by(segment_id=str(segment_uuid)).all()
    member_ids = sorted((UUID(row.golden_id) for row in rows), key=str)
    if not member_ids:
        raise UnprocessableError("segment has no members")                       # 422

    try:
        result = export_segment(member_ids, channel, load_consent_history(member_ids))
    except ValueError as error:                      # channel consent filter removes everyone
        raise UnprocessableError(str(error))                                     # 422

    export_dir = current_app.config["EXPORT_DIR"]
    os.makedirs(export_dir, exist_ok=True)
    write_export_csv(result, os.path.join(export_dir, f"{result.export_id}.csv"))
    return {"export_id": str(result.export_id), "count": result.count}