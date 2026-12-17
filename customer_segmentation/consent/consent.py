"""F-06 consent. History rows are only added; the latest row per purpose wins (R-04)."""
from __future__ import annotations

from sqlalchemy import select

from app.exceptions import NotFoundError, UnprocessableError
from app.extensions import db
from app.models import Consent, GoldenProfile
from segments.rules import PURPOSES
from app.utils import utcnow


def default_flags() -> dict:
    return {p: False for p in PURPOSES}         # no consent until the customer says yes


def all_flags() -> dict[str, dict]:
    """golden_id -> {purpose: bool}, built from the whole history in one query."""
    flags: dict[str, dict] = {}
    for c in db.session.scalars(select(Consent).order_by(Consent.id)):
        flags.setdefault(c.golden_id, default_flags())[c.purpose] = c.granted
    return flags


def current_flags(golden_id: str) -> dict:
    return all_flags().get(golden_id, default_flags())


def set_flags(golden_id: str, changes) -> dict:
    if db.session.get(GoldenProfile, golden_id) is None:
        raise NotFoundError(f"Unknown golden profile: {golden_id}")
    if not isinstance(changes, dict) or not changes:
        raise UnprocessableError("Send at least one consent flag, e.g. {\"marketing_email\": true}")
    for purpose, value in changes.items():
        if purpose not in PURPOSES:
            raise UnprocessableError(f"Unknown purpose '{purpose}'. Use: {', '.join(PURPOSES)}")
        if not isinstance(value, bool):
            raise UnprocessableError(f"'{purpose}' must be true or false")
    for purpose, value in changes.items():
        db.session.add(Consent(golden_id=golden_id, purpose=purpose, granted=value,
                               source="api", changed_at=utcnow()))
    db.session.flush()
    return current_flags(golden_id)
