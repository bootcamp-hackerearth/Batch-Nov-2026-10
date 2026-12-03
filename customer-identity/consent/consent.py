from datetime import date, datetime
from typing import Dict, List
from uuid import UUID

import config
from models import CONSENT_PURPOSES, Consent


def record_consent_change(
    history: List[Consent],
    golden_id: UUID,
    purpose: str,
    granted: bool,
    source: str,
    now: datetime,
) -> Consent:
    change = Consent(golden_id, purpose, granted, source, now)   # validates purpose and source
    history.append(change)
    return change


def current_consent(history: List[Consent], golden_id: UUID) -> Dict[str, bool]:
    flags = {purpose: False for purpose in sorted(CONSENT_PURPOSES)}
    latest = {}
    for position, c in enumerate(history):
        if c.golden_id != golden_id:
            continue
        order = (c.changed_at, position)          # later time wins; later entry breaks ties
        if c.purpose not in latest or order > latest[c.purpose][0]:
            latest[c.purpose] = (order, c)
    for purpose, (_order, c) in latest.items():
        flags[purpose] = c.granted
    return flags


def has_consent(history: List[Consent], golden_id: UUID, purpose: str) -> bool:
    if purpose not in CONSENT_PURPOSES:
        raise ValueError(f"unknown purpose: {purpose}")          # API: 422
    return current_consent(history, golden_id)[purpose]


# ---- R-07: age check ----
def age_on(dob: date, today: date) -> int:
    years = today.year - dob.year
    if (today.month, today.day) < (dob.month, dob.day):
        years -= 1                       # birthday hasn't happened yet this year
    return years


def is_old_enough(golden_id: UUID, birth_dates: Dict[UUID, date], today: date) -> bool:
    dob = birth_dates.get(golden_id)
    if dob is None:
        return True                      # unknown age: R-07 only excludes under-18s
    return age_on(dob, today) >= config.MIN_MARKETING_AGE