import json
from datetime import date

from flask import request, jsonify

from app.api import api_bp
from app.database import db
from app.models import (
    SourceRecord,
    GoldenProfile,
    IdentityLink,
    ReviewQueue
)
from app.services.matching import match_records


ALLOWED_SOURCES = {"pos", "ecommerce", "loyalty"}


def parse_age(value):
    if value is None or value == "":
        return None

    if isinstance(value, bool):
        raise ValueError("age must be a whole number")

    if isinstance(value, str) and value.strip().isdigit():
        value = int(value.strip())

    if not isinstance(value, int):
        raise ValueError("age must be a whole number")

    if value < 0 or value > 120:
        raise ValueError("age must be between 0 and 120")

    return value


def normalize_record(source, data):
    source_id = (
        data.get("source_id")
        or data.get("account_id")
        or data.get("member_id")
    )

    if not source_id:
        raise ValueError("source_id, account_id or member_id is required")

    mobile = data.get("mobile_norm") or data.get("mobile") or data.get("phone")
    email = data.get("email_norm") or data.get("email")
    name = data.get("name_norm") or data.get("name")

    email = email.strip().lower() if email else None
    name = name.strip().lower() if name else None
    mobile = mobile.strip() if mobile else None

    email_verified = data.get("email_verified", False)

    if not isinstance(email_verified, bool):
        raise ValueError("email_verified must be true or false")

    age = parse_age(data.get("age"))

    fields = dict(
        source_system=source,
        source_id=str(source_id),
        mobile_norm=mobile,
        email_norm=email,
        email_verified=email_verified,
        name_norm=name,
        postcode=data.get("postcode")
    )

    # Only overwrite a stored age when the file actually supplies one
    if age is not None:
        fields["age"] = age

    return SourceRecord(**fields)


def record_to_matching_dict(record):
    return {
        "mobile": record.mobile_norm,
        "email": record.email_norm,
        "email_verified": record.email_verified,
        "name": record.name_norm,
        "postcode": record.postcode,
        "total_spend_12m": None
    }


def create_golden_profile(record):
    profile = GoldenProfile(
        mobile=record.mobile_norm,
        email=record.email_norm,
        name=record.name_norm,
        age=record.age,
        first_seen=date.today(),
        last_seen=date.today()
    )

    db.session.add(profile)
    db.session.flush()

    return profile


def create_identity_link(record, profile, match_rule, score):
    link = IdentityLink(
        golden_id=profile.golden_id,
        source_system=record.source_system,
        source_id=record.source_id,
        match_rule=match_rule,
        score=score
    )

    db.session.add(link)


def create_review(record, candidate, result):
    review = ReviewQueue(
        pair={
            "new_record": {
                "source_system": record.source_system,
                "source_id": record.source_id
            },
            "existing_record": {
                "source_system": candidate.source_system,
                "source_id": candidate.source_id
            }
        },
        score=result["score"],
        fields={
            "new_record": record_to_matching_dict(record),
            "existing_record": record_to_matching_dict(candidate)
        },
        status="open"
    )

    db.session.add(review)


def process_source_record(record):
    existing_link = IdentityLink.query.filter_by(
        source_system=record.source_system,
        source_id=record.source_id
    ).first()

    if existing_link:
        return "already_linked"

    existing_records = (
        db.session.query(SourceRecord, IdentityLink)
        .join(
            IdentityLink,
            (
                (SourceRecord.source_system == IdentityLink.source_system)
                & (SourceRecord.source_id == IdentityLink.source_id)
            )
        )
        .filter(
            ~(
                (SourceRecord.source_system == record.source_system)
                & (SourceRecord.source_id == record.source_id)
            )
        )
        .all()
    )

    new_data = record_to_matching_dict(record)

    best_match = None
    best_result = None
    best_link = None

    for candidate, link in existing_records:
        candidate_data = record_to_matching_dict(candidate)
        result = match_records(new_data, candidate_data)

        if result["status"] == "no_match":
            continue

        if best_result is None or result["score"] > best_result["score"]:
            best_match = candidate
            best_result = result
            best_link = link

    if best_match is None:
        profile = create_golden_profile(record)

        create_identity_link(
            record,
            profile,
            "new_customer",
            1.0
        )

        return "golden_profile_created"

    if best_result["status"] == "auto_merge":
        matching_links = []

        for candidate, link in existing_records:
            result = match_records(
                new_data,
                record_to_matching_dict(candidate)
            )

            if result["status"] == "auto_merge":
                matching_links.append(link)

        golden_ids = {link.golden_id for link in matching_links}

        if len(golden_ids) == 1:
            profile = GoldenProfile.query.get(best_link.golden_id)

            create_identity_link(
                record,
                profile,
                best_result["match_rule"],
                best_result["score"]
            )

            # A newly linked record with an age updates the golden profile's age
            if record.age is not None:
                profile.age = record.age

            return "linked_to_existing_profile"

        create_review(record, best_match, best_result)
        return "review_required"

    create_review(record, best_match, best_result)
    return "review_required"


@api_bp.route("/ingest/<source>", methods=["POST"])
def ingest_records(source):
    source = source.strip().lower()

    if source not in ALLOWED_SOURCES:
        return jsonify({
            "error": "Unknown source",
            "source": source
        }), 400

    raw_data = request.get_data(as_text=True)

    if not raw_data.strip():
        return jsonify({
            "error": "Request body cannot be empty"
        }), 400

    loaded = 0
    rejected = 0
    reasons = []

    created_profiles = 0
    linked_profiles = 0
    review_required = 0
    already_linked = 0

    try:
        for line_number, line in enumerate(raw_data.splitlines(), start=1):
            if not line.strip():
                continue

            try:
                data = json.loads(line)

                if not isinstance(data, dict):
                    raise ValueError("Each line must contain a JSON object")

                record = normalize_record(source, data)

                record = db.session.merge(record)
                db.session.flush()

                result = process_source_record(record)

                if result == "golden_profile_created":
                    created_profiles += 1
                elif result == "linked_to_existing_profile":
                    linked_profiles += 1
                elif result == "review_required":
                    review_required += 1
                elif result == "already_linked":
                    already_linked += 1

                loaded += 1

            except (json.JSONDecodeError, ValueError) as error:
                rejected += 1
                reasons.append({
                    "line": line_number,
                    "reason": str(error)
                })

        db.session.commit()

    except Exception:
        db.session.rollback()
        return jsonify({
            "error": "Failed to load records"
        }), 500

    return jsonify({
        "loaded": loaded,
        "rejected": rejected,
        "created_profiles": created_profiles,
        "linked_profiles": linked_profiles,
        "review_required": review_required,
        "already_linked": already_linked,
        "reasons": reasons
    }), 200