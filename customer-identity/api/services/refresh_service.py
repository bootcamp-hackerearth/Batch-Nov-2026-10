from api.db_models import GoldenProfileModel, SegmentMemberModel, SegmentModel
from api.extensions import db
from api.services.store import load_birth_dates, load_consent_history
from segments.refresh import refresh_due_segments


def refresh_due(now) -> list:
    """Refresh every segment that is due. Returns [{segment_id, member_count}, ...]."""
    try:
        segments = [row.to_record() for row in SegmentModel.query.all()]
        profiles = [row.to_record() for row in GoldenProfileModel.query.all()]
        results = refresh_due_segments(segments, profiles, load_consent_history(),
                                       now, load_birth_dates())

        summary = []
        for result in results:
            segment_id = str(result.segment.segment_id)
            existing = {row.golden_id: row for row in
                        SegmentMemberModel.query.filter_by(segment_id=segment_id).all()}
            new_ids = {str(golden_id) for golden_id in result.member_ids}
            for golden_id, row in existing.items():
                if golden_id not in new_ids:
                    db.session.delete(row)                        # no longer matches
            for golden_id in new_ids - existing.keys():
                db.session.add(SegmentMemberModel(segment_id=segment_id, golden_id=golden_id))

            segment_row = db.session.get(SegmentModel, segment_id)
            segment_row.last_refreshed = result.segment.last_refreshed
            segment_row.member_count = result.segment.member_count
            summary.append({"segment_id": segment_id,
                            "member_count": result.segment.member_count})
        db.session.commit()
        return summary
    except Exception:
        db.session.rollback()
        raise