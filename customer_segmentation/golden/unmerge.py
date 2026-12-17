"""Manual identity-link unmerge operation."""
from sqlalchemy import select

from app.exceptions import NotFoundError, UnprocessableError
from app.extensions import db
from app.models import GoldenProfile, IdentityLink
from app.utils import utcnow
from golden.merge import audit
from golden.profiles import max_golden_number, new_profile_row, refresh_profiles


def unmerge(golden_id: str, source_system: str, source_id: str, by: str = "api") -> dict:
    if db.session.get(GoldenProfile, golden_id) is None:
        raise NotFoundError(f"Unknown golden_id: {golden_id}")
    link = db.session.get(IdentityLink, (source_system, source_id))
    if link is None or link.golden_id != golden_id:
        raise NotFoundError(f"{source_system}:{source_id} is not linked to {golden_id}")
    siblings = list(db.session.scalars(
        select(IdentityLink).where(IdentityLink.golden_id == golden_id)
    ))
    if len(siblings) < 2:
        raise UnprocessableError("Cannot unmerge: this is the only source record of the profile")
    new_id = f"G-{max_golden_number() + 1:04d}"
    new_profile_row(new_id)
    link.golden_id = new_id
    link.match_rule, link.score, link.linked_at = "manual_unmerge", 1.0, utcnow()
    audit("unmerge", golden_id, [f"{source_system}:{source_id}"], by)
    refresh_profiles()
    return {"old_golden_id": golden_id, "new_golden_id": new_id}
