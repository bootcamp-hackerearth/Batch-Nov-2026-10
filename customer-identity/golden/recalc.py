"""Golden profile recalculation algorithm (F-05) per RET-CP-04 TDD Section 15."""

import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path
from typing import Any

_PROJECT_DIR = Path(__file__).resolve().parent.parent
if str(_PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(_PROJECT_DIR))

from models import GoldenProfile, SourceRecord


def _pick_best_mobile(
    records: list[SourceRecord],
    verified_mobiles: set[str],
) -> str | None:
    """Verified mobile with latest source date, else latest non-empty mobile."""
    with_mobile = [r for r in records if r.mobile_norm]
    if not with_mobile:
        return None

    verified = [r for r in with_mobile if r.mobile_norm in verified_mobiles]
    pool = verified if verified else with_mobile
    best = max(pool, key=lambda r: r.loaded_at)
    return best.mobile_norm


def _pick_best_email(records: list[SourceRecord]) -> str | None:
    """Verified email with latest date, else latest non-empty email."""
    with_email = [r for r in records if r.email_norm]
    if not with_email:
        return None

    verified = [r for r in with_email if r.email_verified]
    pool = verified if verified else with_email
    best = max(pool, key=lambda r: r.loaded_at)
    return best.email_norm


def _pick_best_name(records: list[SourceRecord]) -> str:
    """Most frequent name_norm; break ties by most recent loaded_at."""
    with_name = [r for r in records if r.name_norm]
    if not with_name:
        return ""

    counts = Counter(r.name_norm for r in with_name)
    latest_seen: dict[str, Any] = {}
    for rec in with_name:
        prev = latest_seen.get(rec.name_norm)
        if prev is None or rec.loaded_at > prev:
            latest_seen[rec.name_norm] = rec.loaded_at

    return max(counts.keys(), key=lambda name: (counts[name], latest_seen[name]))


def recalculate_golden_profile(
    golden_id: str,
    linked_records: list[SourceRecord],
    transactions: list[dict[str, Any]] | None = None,
    verified_mobiles: set[str] | None = None,
    as_of_date: date | None = None,
) -> GoldenProfile:
    """Pure function implementing TDD Section 15 Golden profile recalculation (F-05).

    Each transaction dict (if provided) may include:
    - source_system: str
    - source_id: str
    - tx_date: date
    - amount: float
    - category: str
    """
    if not linked_records:
        raise ValueError("Cannot recalculate GoldenProfile with no linked source records")

    verified_mobiles = verified_mobiles or set()
    transactions = transactions or []
    as_of_date = as_of_date or date.today()
    cutoff_date = as_of_date - timedelta(days=365)

    mobile = _pick_best_mobile(linked_records, verified_mobiles)
    email = _pick_best_email(linked_records)
    name = _pick_best_name(linked_records)

    loaded_dates = [r.loaded_at.date() for r in linked_records]
    first_seen = min(loaded_dates)
    last_seen = max(loaded_dates)

    linked_keys = {r.primary_key for r in linked_records}
    total_spend_12m = 0.0
    visits_12m = 0
    category_spend: dict[str, float] = defaultdict(float)

    for tx in transactions:
        tx_key = (
            str(tx.get("source_system", "")).strip().lower(),
            str(tx.get("source_id", "")).strip(),
        )
        tx_date = tx.get("tx_date")
        if tx_key not in linked_keys or not isinstance(tx_date, date):
            continue
        if cutoff_date <= tx_date <= as_of_date:
            amount = float(tx.get("amount", 0.0))
            total_spend_12m += amount
            visits_12m += 1
            category = str(tx.get("category", "")).strip()
            if category:
                category_spend[category] += amount

    favourite_category = (
        max(category_spend, key=lambda cat: category_spend[cat])
        if category_spend
        else None
    )

    return GoldenProfile(
        golden_id=golden_id,
        mobile=mobile,
        email=email,
        name=name,
        first_seen=first_seen,
        last_seen=last_seen,
        total_spend_12m=round(total_spend_12m, 2),
        visits_12m=visits_12m,
        favourite_category=favourite_category,
    )