from sqlalchemy import func

from api.db_models import GoldenProfileModel, IdentityLinkModel
from api.extensions import db


def list_golden_profiles(limit: int, offset: int, min_records: int) -> dict:
    """Golden profiles with their linked records, most recently active first."""
    counts = (db.session.query(IdentityLinkModel.golden_id.label("golden_id"),
                               func.count().label("record_count"))
              .group_by(IdentityLinkModel.golden_id)
              .having(func.count() >= min_records)
              .subquery())
    base = (db.session.query(GoldenProfileModel, counts.c.record_count)
            .join(counts, counts.c.golden_id == GoldenProfileModel.golden_id))
    total = base.count()
    rows = (base.order_by(GoldenProfileModel.last_seen.desc(), GoldenProfileModel.golden_id)
            .limit(limit).offset(offset).all())

    records_of = {profile.golden_id: [] for profile, _count in rows}
    if records_of:
        links = (IdentityLinkModel.query
                 .filter(IdentityLinkModel.golden_id.in_(list(records_of)))
                 .order_by(IdentityLinkModel.linked_at, IdentityLinkModel.source_system,
                           IdentityLinkModel.source_id)
                 .all())
        for link in links:
            records_of[link.golden_id].append({
                "source_system": link.source_system, "source_id": link.source_id,
                "match_rule": link.match_rule, "score": float(link.score)})

    items = [{
        "golden_id": profile.golden_id, "name": profile.name,
        "first_seen": profile.first_seen.isoformat(), "last_seen": profile.last_seen.isoformat(),
        "total_spend_12m": float(profile.total_spend_12m), "visits_12m": profile.visits_12m,
        "favourite_category": profile.favourite_category,
        "record_count": record_count, "records": records_of[profile.golden_id],
    } for profile, record_count in rows]
    return {"total": total, "limit": limit, "offset": offset, "items": items}