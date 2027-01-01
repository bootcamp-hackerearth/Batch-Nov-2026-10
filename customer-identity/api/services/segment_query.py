from api.db_models import SegmentModel


def list_segments(limit: int, offset: int) -> dict:
    """Saved segments, most recently refreshed first."""
    base = SegmentModel.query
    total = base.count()
    rows = (base.order_by(SegmentModel.last_refreshed.desc(), SegmentModel.segment_id)
            .limit(limit).offset(offset).all())
    items = [{
        "segment_id": row.segment_id,
        "name": row.name,
        "owner": row.owner,
        "member_count": row.member_count,
        "last_refreshed": row.last_refreshed.isoformat(),
    } for row in rows]
    return {"total": total, "limit": limit, "offset": offset, "items": items}