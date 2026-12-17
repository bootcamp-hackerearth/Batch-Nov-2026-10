"""Golden-profile merge operations."""
from sqlalchemy import select

from app.extensions import db
from app.models import Consent, IdentityLink, MergeAudit
from app.utils import utcnow


def audit(action: str, golden_id: str, refs, by: str) -> None:
    db.session.add(MergeAudit(golden_id=golden_id, action=action, source_refs=list(refs),
                              performed_by=by, performed_at=utcnow()))


def absorb(keep: str, other: str, by: str) -> None:
    """Move links and consent history from one profile to another."""
    for link in db.session.scalars(select(IdentityLink)):
        if link.golden_id == other:
            link.golden_id = keep
    for consent in db.session.scalars(select(Consent)):
        if consent.golden_id == other:
            consent.golden_id = keep
    audit("merge", keep, [other], by)
    db.session.flush()
