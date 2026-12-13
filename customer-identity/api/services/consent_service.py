from uuid import UUID

from api.db_models import ConsentModel, GoldenProfileModel, SegmentMemberModel, SegmentModel
from api.errors import NotFoundError, UnprocessableError
from api.extensions import db
from api.services.store import parse_uuid
from consent.consent import current_consent, record_consent_change
from models import CONSENT_PURPOSES, CONSENT_SOURCES, Consent
from segments.refresh import remove_withdrawn


def change_consent(golden_id: str, purpose, granted, source, now) -> dict:
    """Record one consent change. Returns the customer's current flags for all purposes."""
    try:
        golden_uuid = parse_uuid(golden_id)
        if golden_uuid is None or db.session.get(GoldenProfileModel, str(golden_uuid)) is None:
            raise NotFoundError("golden profile not found")                      # 404
        if not isinstance(purpose, str) or purpose not in CONSENT_PURPOSES:
            raise UnprocessableError(f"unknown purpose; use one of {sorted(CONSENT_PURPOSES)}")
        if not isinstance(source, str) or source not in CONSENT_SOURCES:
            raise UnprocessableError(f"unknown source; use one of {sorted(CONSENT_SOURCES)}")
        if not isinstance(granted, bool):
            raise UnprocessableError("granted must be true or false")

        rows = (ConsentModel.query.filter_by(golden_id=str(golden_uuid))
                .order_by(ConsentModel.changed_at, ConsentModel.id).all())
        history = [row.to_record() for row in rows]
        change = record_consent_change(history, golden_uuid, purpose, granted, source, now)
        db.session.add(ConsentModel.from_record(change))
        _remove_from_segments(golden_uuid, change)
        db.session.commit()
        return current_consent(history, golden_uuid)
    except Exception:
        db.session.rollback()
        raise

def _remove_from_segments(golden_uuid: UUID, change: Consent) -> None:
    """R-04: a withdrawn marketing consent removes the customer from all segments."""
    rows = SegmentMemberModel.query.filter_by(golden_id=str(golden_uuid)).all()
    memberships = {UUID(row.segment_id): [golden_uuid] for row in rows}
    if not remove_withdrawn(memberships, change):
        return
    for row in rows:
        if golden_uuid not in memberships[UUID(row.segment_id)]:
            segment = db.session.get(SegmentModel, row.segment_id)
            segment.member_count = max(segment.member_count - 1, 0)
            db.session.delete(row)