from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from typing import List, Optional
from uuid import UUID

from models import GoldenProfile, SourceRecord


@dataclass
class Sale:
    # an extra class which is not in TDD to save sales data
    #  linked with source record by source_system and source_id

    source_system: str
    source_id: str
    category: str
    amount:Decimal
    sold_at: datetime

def pick_mobile(records: List[SourceRecord]) -> Optional[str]:
    with_mobile = [r for r in records if r.mobile_norm]
    if not with_mobile:
        return None
    return max(with_mobile, key=lambda r: r.loaded_at).mobile_norm

def pick_email(records: List[SourceRecord]) -> Optional[str]:
    with_email = [r for r in records if r.email_norm]
    if not with_email:
        return None
    verified = [r for r in with_email if r.email_verified]
    pool = verified or with_email
    return max(pool, key=lambda r: r.loaded_at).email_norm

def pick_name(records: List[SourceRecord]) -> str:
    #taking most recent name or most frequent name

    named = [r for r in records if r.name_norm]
    if not named:
        return ""
    counts=Counter(r.name_norm for r in named)
    latest = {}
    for r in named:
        if r.name_norm not in latest or r.loaded_at > latest[r.name_norm]:
            latest[r.name_norm] = r.loaded_at
    return max(counts, key=lambda n: (counts[n], latest[n]))



def recalculate_golden(
        golden_id: UUID,
        records: List[SourceRecord],
        sales: List[Sale],
        now: datetime,
) -> GoldenProfile:
    if not records:
        raise ValueError("a golden profile needs at least one linked record")

    # only sales of linked records , in last 365 days
    linked_keys = {r.key for r in records}
    window_start = now - timedelta(days=365)
    recent= [
        s for s in sales
        if (s.source_system, s.source_id) in linked_keys
        and window_start <= s.sold_at <=now
    ]

    spend_by_category = defaultdict(Decimal)
    for s in recent:
        spend_by_category[s.category] += Decimal(str(s.amount))

    total_spend = sum(spend_by_category.values(), Decimal("0"))
    if spend_by_category:
        favourite = max(spend_by_category, key=spend_by_category.get)
    else:
        favourite = "Unknown"

    return GoldenProfile(
        golden_id=golden_id,
        mobile=pick_mobile(records),
        email=pick_email(records),
        name=pick_name(records),
        first_seen=min(r.loaded_at.date() for r in records),
        last_seen=max(r.loaded_at.date() for r in records),
        total_spend_12m=total_spend,
        visits_12m=len(recent),
        favourite_category=favourite,
    )