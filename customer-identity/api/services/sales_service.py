from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from uuid import UUID

from sqlalchemy import tuple_

from api.clock import IST
from api.db_models import IdentityLinkModel, SaleModel
from api.extensions import db
from api.services.store import load_group, load_sales, save_profile
from golden.recalc import recalculate_golden
from models import SOURCE_SYSTEMS

MAX_AMOUNT = Decimal("9999999999.99")        # largest value a DECIMAL(12,2) column holds


def save_sales_batch(rows: list, now) -> dict:
    """Save a batch of sales. Returns {loaded, rejected, reasons, profiles_updated}."""
    loaded = 0
    rejected = []
    touched = set()                           # (source_system, source_id) that received sales
    try:
        for row in rows:
            sale, reason = _validate(row, now)
            if reason is None and _already_saved(sale):
                reason = "duplicate sale"
            if reason:
                source_id = row.get("source_id")
                rejected.append({"source_id": source_id if isinstance(source_id, str) else None,
                                 "reason": reason})
                continue
            db.session.add(SaleModel(**sale))
            touched.add((sale["source_system"], sale["source_id"]))
            loaded += 1
        db.session.flush()
        updated = _recalculate_profiles(touched, now)
        db.session.commit()
        return {"loaded": loaded, "rejected": len(rejected), "reasons": rejected,
                "profiles_updated": updated}
    except Exception:
        db.session.rollback()
        raise


def _validate(row: dict, now):
    """Returns (clean_values, None) or (None, reason)."""
    system = row.get("source_system")
    if not isinstance(system, str) or system not in SOURCE_SYSTEMS:
        return None, "unknown source_system"
    source_id = row.get("source_id")
    if not isinstance(source_id, str) or not source_id.strip() or len(source_id.strip()) > 100:
        return None, "invalid source_id"
    category = row.get("category")
    if not isinstance(category, str) or not category.strip() or len(category.strip()) > 100:
        return None, "invalid category"

    amount = row.get("amount")
    if isinstance(amount, bool) or not isinstance(amount, (int, float, str)):
        return None, "invalid amount"
    try:
        amount = Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except InvalidOperation:
        return None, "invalid amount"
    if not amount.is_finite() or amount < 0 or amount > MAX_AMOUNT:
        return None, "invalid amount"

    raw_date = row.get("sold_at")
    if not isinstance(raw_date, str):
        return None, "invalid sold_at"
    try:
        sold_at = datetime.fromisoformat(raw_date.strip())
    except ValueError:
        return None, "invalid sold_at"
    if sold_at.tzinfo is not None:                         # store India time, like everything else
        sold_at = sold_at.astimezone(IST).replace(tzinfo=None)
    sold_at = sold_at.replace(microsecond=0)
    if sold_at > now:
        return None, "sold_at is in the future"

    return {"source_system": system, "source_id": source_id.strip(),
            "category": category.strip(), "amount": amount, "sold_at": sold_at}, None


def _already_saved(sale: dict) -> bool:
    return SaleModel.query.filter_by(**sale).first() is not None


def _recalculate_profiles(touched: set, now) -> int:
    """Recalculate the golden profile of every linked record that received sales."""
    if not touched:
        return 0
    links = IdentityLinkModel.query.filter(
        tuple_(IdentityLinkModel.source_system, IdentityLinkModel.source_id).in_(list(touched))
    ).all()
    golden_ids = {UUID(link.golden_id) for link in links}
    for golden_id in golden_ids:
        records, _links = load_group(golden_id)
        save_profile(recalculate_golden(golden_id, records, load_sales(records), now))
    return len(golden_ids)