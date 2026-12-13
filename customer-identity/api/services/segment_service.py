from api.db_models import GoldenProfileModel, SegmentMemberModel, SegmentModel
from api.errors import UnprocessableError
from api.extensions import db
from api.services.store import load_birth_dates, load_consent_history
from segments.rules import build_segment


def create_segment(name, rule_json, owner, now) -> dict:
    """Build a segment, save it with its members. Returns {segment_id, member_count, samples}."""
    try:
        if not isinstance(name, str) or not name.strip():
            raise UnprocessableError("name is required")
        if not isinstance(owner, str) or not owner.strip():
            raise UnprocessableError("owner must be text")

        profiles = [row.to_record() for row in GoldenProfileModel.query.all()]
        try:
            preview = build_segment(name.strip(), rule_json, owner.strip(), profiles,
                                    load_consent_history(), now, load_birth_dates())
        except (ValueError, TypeError, AttributeError) as error:   # includes R-05 errors
            raise UnprocessableError(f"invalid rule: {error}")

        segment_id = str(preview.segment.segment_id)
        db.session.add(SegmentModel.from_record(preview.segment))
        db.session.flush()                          # the segment must exist before its members
        db.session.add_all([SegmentMemberModel(segment_id=segment_id, golden_id=str(gid))
                            for gid in preview.member_ids])
        db.session.commit()
        return {"segment_id": segment_id,
                "member_count": preview.segment.member_count,
                "samples": preview.samples}
    except Exception:
        db.session.rollback()
        raise