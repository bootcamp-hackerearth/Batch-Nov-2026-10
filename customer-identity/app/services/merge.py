from datetime import datetime

from sqlalchemy import and_, func, select, update

from app.extensions import db
from app.models import (
    SourceRecord, IdentityLink, GoldenProfile, Consent, MergeAudit,
)
from app.utils.errors import ApiError


def safer_age_band(first, second):
    # safety rule: if EITHER profile is a minor, the combined profile stays "under_18"
    if "under_18" in (first, second):
        return "under_18"
    return first or second


def recalculate_golden(golden_id):
    # rebuild the "best" values from ALL records linked to this profile
    # Only mobile, email and name for now (spend/visits/category need sales data).
    
    records = db.session.scalars(
        select(SourceRecord).join(
            IdentityLink,
            and_(
                IdentityLink.source_system == SourceRecord.source_system,
                IdentityLink.source_id == SourceRecord.source_id,
            ),
        ).where(IdentityLink.golden_id == golden_id)
    ).all()
    golden = db.session.get(GoldenProfile, golden_id)
    if golden is None or not records:
        return

    def newest(rows):
        # the record that was loaded most recently
        return max(rows, key=lambda r: r.loaded_at or datetime.min)

    # best mobile: the most recent one
    with_mobile = [r for r in records if r.mobile_norm]
    golden.mobile = newest(with_mobile).mobile_norm if with_mobile else None

    # best email: verified ones first, then the most recent
    with_email = [r for r in records if r.email_norm]
    verified = [r for r in with_email if r.email_verified]
    pool = verified or with_email
    golden.email = newest(pool).email_norm if pool else None

    # name: the most frequent one; if tied, the most recent
    by_name = {}
    for r in records:
        if r.name_norm:
            by_name.setdefault(r.name_norm, []).append(r)
    if by_name:
        golden.name = max(
            by_name,
            key=lambda n: (len(by_name[n]), max(r.loaded_at or datetime.min for r in by_name[n])),
        )
    else:
        golden.name = None


# "stapler" (merge)
def merge_review_pair(review, reviewer):
    # review.a = the NEW record, review.b = the EXISTING record
    link_new = db.session.get(IdentityLink, (review.source_system_a, review.source_id_a))
    link_old = db.session.get(IdentityLink, (review.source_system_b, review.source_id_b))
    if link_new is None or link_old is None:
        raise ApiError("a record of this pair is no longer linked to a profile", 409)

    keep_id = link_old.golden_id
    drop_id = link_new.golden_id
    if keep_id == drop_id:
        return keep_id          # already the same person, nothing to move


    # 1) move every link of the profile being dropped
    moved_links = db.session.scalars(
        select(IdentityLink).where(IdentityLink.golden_id == drop_id)
    ).all()
    refs = [
        {"source_system": link.source_system, "source_id": link.source_id}
        for link in moved_links
    ]
    for link in moved_links:
        link.golden_id = keep_id

    # the pair that was reviewed is recorded as a probabilistic match with its score
    link_new.match_rule = "probabilistic"
    link_new.score = review.score

    # 2) move consent history too (otherwise deleting the profile would break the foreign key)
    db.session.execute(
        update(Consent).where(Consent.golden_id == drop_id).values(golden_id=keep_id)
    )
    db.session.flush()

    # 3) the spare profile is now empty, so delete it (but first keep the safer age band)
    keep_profile = db.session.get(GoldenProfile, keep_id)
    drop_profile = db.session.get(GoldenProfile, drop_id)
    keep_profile.age_band = safer_age_band(keep_profile.age_band, drop_profile.age_band)
    db.session.delete(drop_profile)
    db.session.flush()

    # 4) rebuild the surviving profile and write the audit row
    recalculate_golden(keep_id)
    db.session.add(MergeAudit(
        action="merge",
        golden_id=keep_id,
        source_refs=refs,
        performed_by=reviewer,
    ))
    return keep_id


# "un-stapler" (unmerge)
def unmerge_record(golden_id, source_system, source_id, reason, performed_by="system"):
    # takes ONE source record out of a golden profile and gives it a new profile.

    link = db.session.get(IdentityLink, (source_system, source_id))
    # the record must exist AND belong to this very profile

    if link is None or link.golden_id != golden_id:
        raise ApiError("this source record is not linked to this golden profile", 404)

    # aggregate query: how many records are linked to this profile?
    link_count = db.session.scalar(
        select(func.count()).select_from(IdentityLink).where(IdentityLink.golden_id == golden_id)
    )
    if link_count < 2:
        raise ApiError("cannot unmerge: this is the only record linked to the profile", 422)

    # 1) open a new, empty master card
    record = db.session.get(SourceRecord, (source_system, source_id))
    seen = (record.loaded_at or datetime.now()).date()

    # the age band is copied to the new profile: we can't know which person it described,
    # so the safe side wins
    old_profile = db.session.get(GoldenProfile, golden_id)
    new_golden = GoldenProfile(first_seen=seen, last_seen=seen, age_band=old_profile.age_band)
    
    db.session.add(new_golden)
    db.session.flush()              # this gives new_golden its id

    # 2) move the record's link to the new card
    link.golden_id = new_golden.golden_id
    link.match_rule = "manual"
    link.score = 1.0
    db.session.flush()

    # 3) rebuild both cards from the records they now have
    recalculate_golden(golden_id)
    recalculate_golden(new_golden.golden_id)

    # 4) audit row 
    db.session.add(MergeAudit(
        action="unmerge",
        golden_id=golden_id,
        source_refs=[{
            "source_system": source_system,
            "source_id": source_id,
            "reason": reason,
            "new_golden_id": new_golden.golden_id,
        }],
        performed_by=performed_by,
    ))
    return new_golden.golden_id


# note: the "stapler". Joins two golden profiles into one and tidies the result 