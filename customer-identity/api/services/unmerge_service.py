from api.db_models import GoldenProfileModel, IdentityLinkModel, MergeAuditModel
from api.errors import NotFoundError, UnprocessableError
from api.extensions import db
from api.services.store import load_group, load_sales, parse_uuid, save_profile
from golden.unmerge import unmerge_record


def unmerge(golden_id: str, source_system, source_id, now, performed_by: str) -> str:
    """Split one source record off a golden profile. Returns the new golden_id."""
    try:
        golden_uuid = parse_uuid(golden_id)
        if golden_uuid is None or db.session.get(GoldenProfileModel, str(golden_uuid)) is None:
            raise NotFoundError("golden profile not found")                      # 404
        if (not isinstance(source_system, str) or not source_system
                or not isinstance(source_id, str) or not source_id):
            raise UnprocessableError("source_system and source_id are required")  # 422

        records, links = load_group(golden_uuid)
        if (source_system, source_id) not in {link.key for link in links}:
            raise NotFoundError("record is not linked to this golden profile")    # 404
        if len(links) < 2:
            raise UnprocessableError("cannot unmerge the only link")              # 422

        try:
            result = unmerge_record(golden_uuid, records, links, source_system, source_id,
                                    load_sales(records), now, performed_by)
        except ValueError as error:
            raise UnprocessableError(str(error))

        save_profile(result.original_profile)          # recalculated without the record
        save_profile(result.new_profile)               # recalculated with only the record
        db.session.flush()                             # the new profile must exist first
        row = db.session.get(IdentityLinkModel, (source_system, source_id))
        row.golden_id = str(result.new_link.golden_id)
        row.match_rule = result.new_link.match_rule
        row.score = result.new_link.score
        row.linked_at = result.new_link.linked_at
        db.session.add(MergeAuditModel.from_record(result.audit))
        db.session.commit()
        return str(result.new_profile.golden_id)
    except Exception:
        db.session.rollback()
        raise