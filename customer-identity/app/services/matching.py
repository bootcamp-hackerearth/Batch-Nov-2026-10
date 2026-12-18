from datetime import date

import jellyfish
from flask import current_app
from sqlalchemy import and_

from app.extensions import db
from app.models import (
    SourceRecord, IdentityLink, GoldenProfile, MergeAudit, ReviewQueue, new_uuid,
)


def name_similarity(name_a, name_b):
    # Jaro-Winkler gives 0 to 1.1 means identical names.
    if not name_a or not name_b:
        return 0.0
    return jellyfish.jaro_winkler_similarity(name_a, name_b)


def combine_score(name_sim, address_sim, pattern_sim):
    return round(0.5 * name_sim + 0.3 * address_sim + 0.2 * pattern_sim, 3)


def decide(score, auto_threshold=0.90, review_threshold=0.70):
    # 0.90 or more merge, 0.70 to 0.89 review, below 0.70 nothing
    if score >= auto_threshold:
        return "merge"
    if score >= review_threshold:
        return "review"
    return "none"


def _linked_records():
    # helper query = "records that already belong to a golden profile"
    return db.session.query(SourceRecord, IdentityLink).join(
        IdentityLink,
        and_(
            IdentityLink.source_system == SourceRecord.source_system,
            IdentityLink.source_id == SourceRecord.source_id,
        ),
    )


def find_deterministic_match(record):
    # verified email on both sides, OR same mobile. Never name alone 
    if record.email_norm and record.email_verified:
        row = _linked_records().filter(
            SourceRecord.email_norm == record.email_norm,
            SourceRecord.email_verified.is_(True),
        ).first()
        if row:
            return row.IdentityLink, "email"

    if record.mobile_norm:
        row = _linked_records().filter(
            SourceRecord.mobile_norm == record.mobile_norm,
        ).first()
        if row:
            return row.IdentityLink, "mobile"

    return None, None


def find_probabilistic_match(record, name_min=0.85, auto_threshold=0.90, review_threshold=0.70):
    # same postcode AND similar name. Picks the best candidate.
    if not record.name_norm or not record.postcode:
        return None, 0.0, "none"

    rows = _linked_records().filter(SourceRecord.postcode == record.postcode).all()

    best_link, best_score = None, 0.0
    for other, link in rows:
        name_sim = name_similarity(record.name_norm, other.name_norm)
        if name_sim < name_min:
            continue
       
        score = combine_score(name_sim, 1.0, 0.0)
        if score > best_score:
            best_link, best_score = link, score

    if best_link is None:
        return None, 0.0, "none"
    return best_link, best_score, decide(best_score, auto_threshold, review_threshold)


def save_and_link(cleaned):
    # handles ONE clean record. The caller commits.
    # returns: "created", "merged", "review" or "reloaded"
    config = current_app.config
    key = (cleaned["source_system"], cleaned["source_id"])

    # 1. save the raw record (update it if we already have it)
    record = db.session.get(SourceRecord, key)
    if record is None:
        record = SourceRecord(**cleaned)
        db.session.add(record)
    else:
        for field, value in cleaned.items():
            setattr(record, field, value)
        record.loaded_at = db.func.now()
    db.session.flush()      # send to the database now so the queries below can see it

    # a record that is already pinned to a golden profile is just reloaded
    if db.session.get(IdentityLink, key) is not None:
        return "reloaded"

    # 2. sure match first
    match_link, match_rule = find_deterministic_match(record)
    score = 1.0
    outcome = "created"

    # 3. maybe match, only if there was no sure match
    if match_link is None:
        candidate, score, decision = find_probabilistic_match(
            record,
            config["NAME_SIM_MIN"],
            config["MATCH_AUTO_THRESHOLD"],
            config["MATCH_REVIEW_THRESHOLD"],
        )
        if decision == "merge":
            match_link, match_rule = candidate, "probabilistic"
        elif decision == "review":
            outcome = "review"
            current_app.logger.info(
                "review candidate: %s:%s ~ %s:%s score %.3f",
                record.source_system, record.source_id,
                candidate.source_system, candidate.source_id, score,
            )

            # put the pair in the review tray (a = new record, b = existing record)
            db.session.add(ReviewQueue(
                source_system_a=record.source_system,
                source_id_a=record.source_id,
                source_system_b=candidate.source_system,
                source_id_b=candidate.source_id,
                score=score,
            ))

    # 4a: nobody to join -> open a new master card
    if match_link is None:
        golden = GoldenProfile(
            golden_id=new_uuid(),
            mobile=record.mobile_norm,
            email=record.email_norm,
            name=record.name_norm,
            first_seen=date.today(),
            last_seen=date.today(),
        )
        db.session.add(golden)
        db.session.flush()

        # 'manual' = the record that started this profile (no other rule value fits)
        db.session.add(IdentityLink(
            golden_id=golden.golden_id,
            source_system=record.source_system,
            source_id=record.source_id,
            match_rule="manual",
            score=1.0,
        ))
        return outcome


    #4b: join the existing master card

    golden = db.session.get(GoldenProfile, match_link.golden_id)
    # fill blanks only. the full "best value" recalculation comes with the merge service

    if not golden.mobile and record.mobile_norm:
        golden.mobile = record.mobile_norm
    if not golden.email and record.email_norm:
        golden.email = record.email_norm
    if not golden.name and record.name_norm:
        golden.name = record.name_norm
    golden.last_seen = date.today()

    db.session.add(IdentityLink(
        golden_id=golden.golden_id,
        source_system=record.source_system,
        source_id=record.source_id,
        match_rule=match_rule,
        score=score,
    ))

    # every merge is written to merge_audit
    db.session.add(MergeAudit(
        action="merge",
        golden_id=golden.golden_id,
        source_refs=[{"source_system": record.source_system, "source_id": record.source_id}],
        performed_by="system",
    ))
    return "merged"