from collections import defaultdict
from datetime import date
from typing import Dict, List, Tuple
from uuid import UUID

from sqlalchemy import and_, tuple_

from api.db_models import (ConsentModel, GoldenProfileModel, IdentityLinkModel,
                           SaleModel, SourceRecordModel)
from api.extensions import db
from golden.recalc import Sale
from models import Consent, GoldenProfile, IdentityLink, SourceRecord


def load_source_records(keys) -> List[SourceRecord]:
    """Source records for a list of (source_system, source_id) keys."""
    if not keys:
        return []
    rows = SourceRecordModel.query.filter(
        tuple_(SourceRecordModel.source_system, SourceRecordModel.source_id).in_(list(keys))
    ).all()
    return [row.to_record() for row in rows]


def load_group(golden_id: UUID) -> Tuple[List[SourceRecord], List[IdentityLink]]:
    """The links of one golden profile and the source records they point to."""
    rows = IdentityLinkModel.query.filter_by(golden_id=str(golden_id)).all()
    links = [row.to_record() for row in rows]
    return load_source_records([link.key for link in links]), links


def load_sales(records: List[SourceRecord]) -> List[Sale]:
    """All sales of the given source records (the 365-day window is applied later)."""
    keys = [record.key for record in records]
    if not keys:
        return []
    rows = SaleModel.query.filter(
        tuple_(SaleModel.source_system, SaleModel.source_id).in_(keys)
    ).all()
    return [row.to_record() for row in rows]


def save_profile(profile: GoldenProfile) -> None:
    """Insert the golden profile, or update it if that golden_id already exists."""
    row = db.session.get(GoldenProfileModel, str(profile.golden_id))
    if row is None:
        db.session.add(GoldenProfileModel.from_record(profile))
        return
    row.mobile = profile.mobile
    row.email = profile.email
    row.name = profile.name
    row.first_seen = profile.first_seen
    row.last_seen = profile.last_seen
    row.total_spend_12m = profile.total_spend_12m
    row.visits_12m = profile.visits_12m
    row.favourite_category = profile.favourite_category

def spend_vectors(records: List[SourceRecord]) -> dict:
    """{(source_system, source_id): {category: total spend}} for these records."""
    vectors = defaultdict(lambda: defaultdict(float))
    for sale in load_sales(records):
        vectors[(sale.source_system, sale.source_id)][sale.category] += float(sale.amount)
    return {key: dict(totals) for key, totals in vectors.items()}

def parse_uuid(value):
    """A UUID from text, or None when the text is not a valid UUID."""
    try:
        return UUID(str(value))
    except ValueError:
        return None


def load_consent_history(golden_ids=None) -> List[Consent]:
    """Consent changes, oldest first. Pass golden_ids to load only those customers."""
    query = ConsentModel.query
    if golden_ids is not None:
        if not golden_ids:
            return []
        query = query.filter(ConsentModel.golden_id.in_([str(g) for g in golden_ids]))
    rows = query.order_by(ConsentModel.changed_at, ConsentModel.id).all()
    return [row.to_record() for row in rows]


def load_birth_dates() -> Dict[UUID, date]:
    """Date of birth per golden profile, taken from its linked source records (R-07).
    If several records have one, the most recently loaded record wins."""
    rows = (db.session.query(IdentityLinkModel.golden_id,
                             SourceRecordModel.date_of_birth,
                             SourceRecordModel.loaded_at)
            .select_from(IdentityLinkModel)
            .join(SourceRecordModel,
                  and_(SourceRecordModel.source_system == IdentityLinkModel.source_system,
                       SourceRecordModel.source_id == IdentityLinkModel.source_id))
            .filter(SourceRecordModel.date_of_birth.isnot(None))
            .order_by(SourceRecordModel.loaded_at)
            .all())
    return {UUID(row.golden_id): row.date_of_birth for row in rows}