from typing import Dict, List, Optional, Set, Tuple
from uuid import UUID, uuid4

from sqlalchemy import and_, or_, tuple_

from api.db_models import (IdentityLinkModel, MergeAuditModel, ReviewQueueModel,
                           SourceRecordModel)
from api.extensions import db
from api.services.merge_service import merge_profiles
from api.services.store import load_group, load_sales, save_profile, spend_vectors
from golden.merge import merge_records
from golden.recalc import recalculate_golden
from ingest.normalise import load_records
from matching.deterministic import deterministic_rule
from matching.probabilistic import score_match
from models import IdentityLink, ReviewItem, SourceRecord

# longest text each column can hold
FIELD_LIMITS = {"source_id": 100, "email_norm": 254, "name_norm": 200,
                "postcode": 20, "address_line": 200}


def ingest_records(source: str, rows: List[dict], now, performed_by: str = "system") -> dict:
    """Load one batch. Returns {loaded, rejected, reasons}. Raises ValueError for an unknown source."""
    records, rejected = load_records(source, rows, now)
    loaded = 0
    try:
        for record in records:
            reason = _check_fields(record) or _ingest_one(record, now, performed_by)
            if reason:
                rejected.append({"source_id": record.source_id, "reason": reason})
            else:
                loaded += 1
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return {"loaded": loaded, "rejected": len(rejected), "reasons": rejected}


def _check_fields(record: SourceRecord) -> Optional[str]:
    """Reject values the database could not hold (too long, or not text)."""
    for name, limit in FIELD_LIMITS.items():
        value = getattr(record, name)
        if value is None:
            continue
        if not isinstance(value, str):
            return f"{name} must be text"
        if len(value) > limit:
            return f"{name} too long"
    return None


def _ingest_one(record: SourceRecord, now, performed_by: str) -> Optional[str]:
    """Save one record and link it. Returns a rejection reason, or None if it was loaded."""
    already = SourceRecordModel.query.filter_by(
        source_system=record.source_system, source_id=record.source_id).first()
    if already:
        return "already loaded"

    matches = _find_matches(record)
    golden_ids = _golden_ids_of([other for other, _rule in matches])
    if len(golden_ids) > 1:
        return "matches more than one golden profile (manual merge needed)"

    db.session.add(SourceRecordModel.from_record(record))
    db.session.flush()                      # the record must exist before its link

    if not golden_ids:
        new_golden_id = _create_profile(record, now)
        _probabilistic_step(record, new_golden_id, now, performed_by)
    else:
        rule = "email" if any(rule == "email" for _other, rule in matches) else "mobile"
        _merge_into(next(iter(golden_ids)), record, rule, now, performed_by)
    return None


def _find_matches(record: SourceRecord) -> List[Tuple[SourceRecord, str]]:
    """Earlier records that match this one by verified email or mobile (R-02)."""
    conditions = []
    if record.email_verified and record.email_norm:
        conditions.append(SourceRecordModel.email_norm == record.email_norm)
    if record.mobile_norm:
        conditions.append(SourceRecordModel.mobile_norm == record.mobile_norm)
    if not conditions:
        return []

    matches = []
    for row in SourceRecordModel.query.filter(or_(*conditions)).all():
        other = row.to_record()
        rule = deterministic_rule(other, record)      # exact check in Python
        if rule:
            matches.append((other, rule))
    return matches


def _golden_ids_of(records: List[SourceRecord]) -> Set[UUID]:
    """Which golden profiles these records already belong to."""
    keys = [record.key for record in records]
    if not keys:
        return set()
    rows = IdentityLinkModel.query.filter(
        tuple_(IdentityLinkModel.source_system, IdentityLinkModel.source_id).in_(keys)
    ).all()
    return {UUID(row.golden_id) for row in rows}


def _create_profile(record: SourceRecord, now) -> UUID:
    """No match: the record becomes a new golden profile of its own."""
    golden_id = uuid4()
    profile = recalculate_golden(golden_id, [record], load_sales([record]), now)
    save_profile(profile)
    db.session.flush()                      # the profile must exist before its link
    link = IdentityLink(golden_id, record.source_system, record.source_id, "manual", 1.0, now)
    db.session.add(IdentityLinkModel.from_record(link))
    db.session.flush()
    return golden_id


def _merge_into(golden_id: UUID, record: SourceRecord, rule: str, now, performed_by: str) -> None:
    """Match found: add the record to the existing golden profile and write the audit row."""
    existing, _links = load_group(golden_id)
    everyone = existing + [record]
    result = merge_records(everyone, rule, 1.0, load_sales(everyone), now,
                           performed_by=performed_by, golden_id=golden_id)
    save_profile(result.profile)
    db.session.flush()
    for link in result.links:
        if link.key == record.key:          # links of the older records stay as they were
            db.session.add(IdentityLinkModel.from_record(link))
    db.session.add(MergeAuditModel.from_record(result.audit))


def _probabilistic_step(record: SourceRecord, new_golden_id: UUID, now, performed_by: str) -> None:
    """Compare a record with the same-postcode records (F-03, R-03)."""
    if not record.postcode:
        return
    rows = SourceRecordModel.query.filter(
        SourceRecordModel.postcode == record.postcode,
        ~and_(SourceRecordModel.source_system == record.source_system,
              SourceRecordModel.source_id == record.source_id),
    ).all()
    candidates = [row.to_record() for row in rows]
    if not candidates:
        return

    golden_of = _golden_ids_by_key(candidates)
    spends = spend_vectors(candidates + [record])

    best: Dict[UUID, tuple] = {}            # best score per existing golden profile
    for other in candidates:
        golden_id = golden_of.get(other.key)
        if golden_id is None or golden_id == new_golden_id:
            continue
        result = score_match(other, record, other.address_line, record.address_line,
                             spends.get(other.key), spends.get(record.key))
        if result.match_rule != "probabilistic":     # below 0.70, or a deterministic match
            continue
        if golden_id not in best or result.score > best[golden_id][1].score:
            best[golden_id] = (other, result)

    merge_target = None
    for golden_id, (other, result) in sorted(best.items(),
                                             key=lambda item: item[1][1].score, reverse=True):
        if result.decision == "merge" and merge_target is None:
            merge_target = (golden_id, result.score)         # only the best one is merged
        else:
            _queue_review(other, record, result.score, now)
    if merge_target:
        merge_profiles(merge_target[0], new_golden_id, "probabilistic",
                       merge_target[1], now, performed_by)


def _golden_ids_by_key(records: List[SourceRecord]) -> Dict[tuple, UUID]:
    """Which golden profile each of these source records belongs to."""
    keys = [record.key for record in records]
    rows = IdentityLinkModel.query.filter(
        tuple_(IdentityLinkModel.source_system, IdentityLinkModel.source_id).in_(keys)
    ).all()
    return {(row.source_system, row.source_id): UUID(row.golden_id) for row in rows}


def _queue_review(a: SourceRecord, b: SourceRecord, score, now) -> None:
    """Put a probable pair in the review queue (once per pair)."""
    first, second = sorted([a, b], key=lambda record: record.key)
    already = ReviewQueueModel.query.filter_by(
        record_a_system=first.source_system, record_a_id=first.source_id,
        record_b_system=second.source_system, record_b_id=second.source_id).first()
    if already:
        return
    item = ReviewItem(uuid4(), first.key, second.key, score, now)
    db.session.add(ReviewQueueModel.from_record(item))