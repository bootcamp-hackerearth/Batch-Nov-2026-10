"""Golden-profile aggregation and recalculation."""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from sqlalchemy import select

from app.extensions import db
from app.models import GoldenProfile, IdentityLink, MergeAudit, SourceRecord
from app.utils import utcnow


def _all_of(model) -> list:
    return list(db.session.scalars(select(model)))


def _record_key(record) -> tuple[str, str]:
    return (record.source_system, record.source_id)


def max_golden_number() -> int:
    """Return the highest ID ever used, including merged-away profiles."""
    ids = set(db.session.scalars(select(GoldenProfile.golden_id)))
    ids.update(db.session.scalars(select(IdentityLink.golden_id)))
    audits = _all_of(MergeAudit)
    for audit in audits:
        ids.add(audit.golden_id)
        if audit.action == "merge":
            ids.update(audit.source_refs or [])
    numbers = []
    for golden_id in ids:
        match = re.fullmatch(r"G-(\d+)", str(golden_id))
        if match:
            numbers.append(int(match.group(1)))
    return max(numbers, default=0)


def new_profile_row(golden_id: str) -> None:
    now = utcnow()
    db.session.add(GoldenProfile(golden_id=golden_id, first_seen=now, last_seen=now))
    db.session.flush()


def build_profile_data(records) -> dict:
    """Choose representative fields and aggregate metrics from linked source records."""
    def best(attr, verified_attr):
        candidates = [r for r in records if getattr(r, attr)]
        candidates.sort(key=lambda r: (bool(getattr(r, verified_attr)), r.loaded_at), reverse=True)
        return getattr(candidates[0], attr) if candidates else None

    names = Counter(r.name_norm for r in records if r.name_norm)
    categories = Counter(r.category for r in records if r.category)
    bands = [r.age_band for r in records if r.age_band]
    return {
        "mobile": best("mobile_norm", "mobile_verified"),
        "email": best("email_norm", "email_verified"),
        "name": names.most_common(1)[0][0] if names else "",
        "first_seen": min(r.loaded_at for r in records),
        "last_seen": max(r.loaded_at for r in records),
        "total_spend_12m": sum(r.spend for r in records),
        "visits_12m": sum(r.visits for r in records),
        "favourite_category": categories.most_common(1)[0][0] if categories else None,
        "age_band": bands[0] if bands else None,
    }


def refresh_profiles() -> None:
    """Recalculate every golden profile from its linked source records."""
    db.session.flush()
    records = {_record_key(record): record for record in _all_of(SourceRecord)}
    groups = defaultdict(list)
    for link in _all_of(IdentityLink):
        record = records.get((link.source_system, link.source_id))
        if record:
            groups[link.golden_id].append(record)

    existing = {profile.golden_id: profile for profile in _all_of(GoldenProfile)}
    for golden_id, linked_records in groups.items():
        profile = existing.pop(golden_id, None)
        if profile is None:
            profile = GoldenProfile(golden_id=golden_id)
            db.session.add(profile)
        for column, value in build_profile_data(linked_records).items():
            setattr(profile, column, value)
    for orphan in existing.values():
        db.session.delete(orphan)
    db.session.flush()
