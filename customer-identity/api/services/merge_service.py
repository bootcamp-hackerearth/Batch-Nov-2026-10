from uuid import UUID

from api.db_models import (ConsentModel, GoldenProfileModel, IdentityLinkModel,
                           MergeAuditModel)
from api.extensions import db
from api.services.store import load_group, load_sales, save_profile
from golden.merge import merge_records


def merge_profiles(survivor_id: UUID, absorbed_id: UUID, rule: str, score,
                   now, performed_by: str) -> None:
    """Merge the 'absorbed' golden profile into the 'survivor' one."""
    survivor_records, _ = load_group(survivor_id)
    absorbed_records, absorbed_links = load_group(absorbed_id)
    everyone = survivor_records + absorbed_records

    result = merge_records(everyone, rule, score, load_sales(everyone), now,
                           performed_by=performed_by, golden_id=survivor_id)
    save_profile(result.profile)

    # links of the absorbed profile now belong to the survivor; older links stay as they were
    new_links = {link.key: link for link in result.links}
    for old in absorbed_links:
        row = db.session.get(IdentityLinkModel, old.key)
        new = new_links[old.key]
        row.golden_id = str(survivor_id)
        row.match_rule = new.match_rule
        row.score = new.score
        row.linked_at = new.linked_at

    # the consent history moves too, so nothing is lost
    ConsentModel.query.filter_by(golden_id=str(absorbed_id)).update(
        {"golden_id": str(survivor_id)}, synchronize_session=False)
    db.session.flush()          # nothing may point at the absorbed profile before we delete it

    db.session.delete(db.session.get(GoldenProfileModel, str(absorbed_id)))
    db.session.add(MergeAuditModel.from_record(result.audit))
    db.session.flush()