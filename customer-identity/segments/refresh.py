from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta, timezone
from typing import Dict, List, Optional
from uuid import UUID

from consent.consent import current_consent, is_old_enough
from models import Consent, GoldenProfile, Segment
from segments.rules import evaluate_rule, validate_rule

IST = timezone(timedelta(hours=5, minutes=30))   # India Standard Time
REFRESH_HOUR = 3                                  # F-08: daily at 03:00 IST
CONSENT_REMOVAL_HOURS = 24                        # R-04
MARKETING_PURPOSES = {"marketing_email", "marketing_sms", "marketing_whatsapp"}


def to_ist(moment: datetime) -> datetime:
    if moment.tzinfo is None:
        return moment.replace(tzinfo=IST)
    return moment.astimezone(IST)


def last_scheduled_refresh(now: datetime) -> datetime:
    now = to_ist(now)
    today_run = now.replace(hour=REFRESH_HOUR, minute=0, second=0, microsecond=0)
    return today_run if now >= today_run else today_run - timedelta(days=1)


def next_scheduled_refresh(now: datetime) -> datetime:
    return last_scheduled_refresh(now) + timedelta(days=1)


def is_refresh_due(segment: Segment, now: datetime) -> bool:
    return to_ist(segment.last_refreshed) < last_scheduled_refresh(now)


@dataclass
class RefreshResult:
    segment: Segment
    member_ids: List[UUID]


def refresh_segment(
    segment: Segment,
    profiles: List[GoldenProfile],
    consent_history: List[Consent],
    now: datetime,
    birth_dates: Optional[Dict[UUID, date]] = None,
) -> RefreshResult:
    validate_rule(segment.rule_json)
    member_ids = []
    for profile in profiles:
        if not is_old_enough(profile.golden_id, birth_dates or {}, now.date()):
            continue                                   # R-07
        flags = current_consent(consent_history, profile.golden_id)
        if evaluate_rule(segment.rule_json, profile, flags):
            member_ids.append(profile.golden_id)
    updated = replace(segment, last_refreshed=now, member_count=len(member_ids))
    return RefreshResult(updated, member_ids)


def refresh_due_segments(
    segments: List[Segment],
    profiles: List[GoldenProfile],
    consent_history: List[Consent],
    now: datetime,
    birth_dates: Optional[Dict[UUID, date]] = None,
) -> List[RefreshResult]:
    return [refresh_segment(s, profiles, consent_history, now, birth_dates)
            for s in segments if is_refresh_due(s, now)]


# ---- R-04: removal when marketing consent is withdrawn ----
def remove_withdrawn(memberships: Dict[UUID, List[UUID]], change: Consent) -> int:
    """memberships maps segment_id to its list of member ids.
    Returns how many segments the customer was removed from."""
    if change.granted or change.purpose not in MARKETING_PURPOSES:
        return 0
    removed = 0
    for members in memberships.values():
        if change.golden_id in members:
            members.remove(change.golden_id)
            removed += 1
    return removed


def within_24_hours(withdrawn_at: datetime, removed_at: datetime) -> bool:
    return to_ist(removed_at) - to_ist(withdrawn_at) <= timedelta(hours=CONSENT_REMOVAL_HOURS)