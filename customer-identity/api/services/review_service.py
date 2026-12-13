from uuid import UUID

from api.db_models import (GoldenProfileModel, IdentityLinkModel, ReviewQueueModel,
                           SourceRecordModel)
from api.errors import ConflictError, NotFoundError, UnprocessableError
from api.extensions import db
from api.services.merge_service import merge_profiles
from matching.probabilistic import decide_review


def list_open_items() -> list:
    """Open review items, oldest first (GET /review-queue)."""
    rows = (ReviewQueueModel.query.filter_by(status="open")
            .order_by(ReviewQueueModel.created_at, ReviewQueueModel.item_id).all())
    items = []
    for row in rows:
        a = db.session.get(SourceRecordModel, (row.record_a_system, row.record_a_id))
        b = db.session.get(SourceRecordModel, (row.record_b_system, row.record_b_id))
        items.append({
            "item_id": row.item_id,
            "pair": [{"source_system": row.record_a_system, "source_id": row.record_a_id},
                     {"source_system": row.record_b_system, "source_id": row.record_b_id}],
            "score": float(row.score),
            # only what the score used: no mobile or email is shown to the reviewer
            "fields": {"name": [a.name_norm, b.name_norm],
                       "postcode": [a.postcode, b.postcode],
                       "address_line": [a.address_line, b.address_line]},
            "created_at": row.created_at.isoformat(),
        })
    return items


def decide_item(item_id: str, decision, reviewer, now) -> str:
    """Record a reviewer's decision (POST /review-queue/{id}/decision). Returns the new status."""
    try:
        row = _get_item(item_id)                                  # 404
        if decision not in ("merge", "keep_separate"):
            raise UnprocessableError("decision must be 'merge' or 'keep_separate'")   # 422
        if not isinstance(reviewer, str) or not reviewer.strip():
            raise UnprocessableError("reviewer is required")                          # 422
        if row.status != "open":
            raise ConflictError("review item already decided")                        # 409

        reviewer = reviewer.strip()
        item = row.to_record()
        decide_review(item, decision, reviewer, now)               # Sprint 1: sets status
        if decision == "merge":
            _merge_pair(item, now, reviewer)

        row.status = item.status
        row.decided_by = item.decided_by
        row.decided_at = item.decided_at
        db.session.commit()
        return item.status
    except Exception:
        db.session.rollback()
        raise


def _get_item(item_id: str) -> ReviewQueueModel:
    try:
        key = str(UUID(item_id))
    except ValueError:
        raise NotFoundError("review item not found")
    row = db.session.get(ReviewQueueModel, key)
    if row is None:
        raise NotFoundError("review item not found")
    return row


def _golden_of(key):
    link = db.session.get(IdentityLinkModel, key)
    return UUID(link.golden_id) if link else None


def _merge_pair(item, now, reviewer: str) -> None:
    """The reviewer said merge: join the two golden profiles of the pair."""
    golden_a = _golden_of(item.record_a)
    golden_b = _golden_of(item.record_b)
    if golden_a is None or golden_b is None:
        raise UnprocessableError("a record in this pair has no golden profile")
    if golden_a == golden_b:
        return                                   # already the same customer
    rows = [db.session.get(GoldenProfileModel, str(g)) for g in (golden_a, golden_b)]
    rows.sort(key=lambda r: (r.first_seen, r.golden_id))         # older profile survives
    merge_profiles(UUID(rows[0].golden_id), UUID(rows[1].golden_id),
                   "probabilistic", item.score, now, reviewer)