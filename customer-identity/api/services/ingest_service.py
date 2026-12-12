from typing import List, Optional, Set, Tuple
from uuid import UUID, uuid4

from sqlalchemy import or_, tuple_

from api.db_models import IdentityLinkModel, MergeAuditModel, SourceRecordModel
from api.extensions import db
from api.services.store import load_group, load_sales, save_profile
from golden.merge import merge_records
from golden.recalc import recalculate_golden
from ingest.normalise import load_records
from matching.deterministic import deterministic_rule
from models import IdentityLink, SourceRecord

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
        _create_profile(record, now)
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


def _create_profile(record: SourceRecord, now) -> None:
    """No match: the record becomes a new golden profile of its own."""
    golden_id = uuid4()
    profile = recalculate_golden(golden_id, [record], load_sales([record]), now)
    save_profile(profile)
    db.session.flush()                      # the profile must exist before its link
    link = IdentityLink(golden_id, record.source_system, record.source_id, "manual", 1.0, now)
    db.session.add(IdentityLinkModel.from_record(link))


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