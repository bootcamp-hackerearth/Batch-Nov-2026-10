import uuid
from collections import Counter
from datetime import datetime, timezone

from flask import request, jsonify

from app.api import api_bp
from app.database import db
from app.models import (
    GoldenProfile,
    IdentityLink,
    SourceRecord,
    Consent,
    MergeAudit
)


ALLOWED_PURPOSES = {
    "marketing_email",
    "marketing_sms",
    "marketing_whatsapp",
    "analytics"
}

ALLOWED_SOURCES = {
    "store",
    "web",
    "app",
    "call_centre"
}


def recalculate_profile(golden_id):
    profile = db.session.get(GoldenProfile, golden_id)

    links = IdentityLink.query.filter_by(
        golden_id=golden_id
    ).all()

    records = []

    for link in links:
        record = db.session.get(
            SourceRecord,
            (link.source_system, link.source_id)
        )

        if record:
            records.append(record)

    if not profile or not records:
        return

    latest_records = sorted(
        records,
        key=lambda record: record.loaded_at or datetime.min.replace(
            tzinfo=timezone.utc
        )
    )

    verified_emails = [
        record for record in records
        if record.email_norm and record.email_verified
    ]

    if verified_emails:
        profile.email = max(
            verified_emails,
            key=lambda record: record.loaded_at
        ).email_norm
    else:
        emails = [
            record for record in records
            if record.email_norm
        ]

        profile.email = (
            max(emails, key=lambda record: record.loaded_at).email_norm
            if emails else None
        )

    mobile_records = [
        record for record in records
        if record.mobile_norm
    ]

    profile.mobile = (
        max(mobile_records, key=lambda record: record.loaded_at).mobile_norm
        if mobile_records else None
    )

    names = [
        record for record in records
        if record.name_norm
    ]

    if names:
        counts = Counter(record.name_norm for record in names)
        highest_count = max(counts.values())

        most_frequent_names = {
            name for name, count in counts.items()
            if count == highest_count
        }

        latest_name_record = max(
            (
                record for record in names
                if record.name_norm in most_frequent_names
            ),
            key=lambda record: record.loaded_at
        )

        profile.name = latest_name_record.name_norm

    aged_records = [
        record for record in records
        if record.age is not None
    ]

    if aged_records:
        profile.age = max(
            aged_records,
            key=lambda record: record.loaded_at
        ).age

    loaded_dates = [
        record.loaded_at.date()
        for record in records
        if record.loaded_at
    ]

    if loaded_dates:
        profile.first_seen = min(loaded_dates)
        profile.last_seen = max(loaded_dates)


@api_bp.route("/golden/<golden_id>/unmerge", methods=["POST"])
def unmerge_customer(golden_id):
    profile = db.session.get(GoldenProfile, golden_id)

    if profile is None:
        return jsonify({
            "error": "Golden profile not found"
        }), 404

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Invalid JSON request body"
        }), 400

    source_system = data.get("source_system")
    source_id = data.get("source_id")
    reason = data.get("reason")

    if not source_system or not source_id or not reason:
        return jsonify({
            "error": "source_system, source_id and reason are required"
        }), 400

    link = db.session.get(
        IdentityLink,
        (source_system, source_id)
    )

    if link is None or link.golden_id != golden_id:
        return jsonify({
            "error": "Source record is not linked to this golden profile"
        }), 404

    links = IdentityLink.query.filter_by(
        golden_id=golden_id
    ).all()

    if len(links) <= 1:
        return jsonify({
            "error": "Cannot unmerge the only identity link"
        }), 422

    source_record = db.session.get(
        SourceRecord,
        (source_system, source_id)
    )

    if source_record is None:
        return jsonify({
            "error": "Source record not found"
        }), 404

    new_golden_id = str(uuid.uuid4())

    try:
        new_profile = GoldenProfile(
            golden_id=new_golden_id,
            mobile=source_record.mobile_norm,
            email=source_record.email_norm,
            name=source_record.name_norm,
            age=source_record.age,
            first_seen=source_record.loaded_at.date(),
            last_seen=source_record.loaded_at.date(),
            total_spend_12m=0,
            visits_12m=0,
            favourite_category=None
        )

        db.session.add(new_profile)
        db.session.flush()

        db.session.delete(link)
        db.session.flush()

        new_link = IdentityLink(
            golden_id=new_golden_id,
            source_system=source_system,
            source_id=source_id,
            match_rule="manual",
            score=1.000
        )

        db.session.add(new_link)

        recalculate_profile(golden_id)
        recalculate_profile(new_golden_id)

        audit = MergeAudit(
            action="unmerge",
            golden_id=golden_id,
            source_refs=[
                {
                    "source_system": source_system,
                    "source_id": source_id
                }
            ],
            performed_by="system"
        )

        db.session.add(audit)
        db.session.commit()

    except Exception:
        db.session.rollback()
        return jsonify({
            "error": "Failed to unmerge customer"
        }), 500

    return jsonify({
        "new_golden_id": new_golden_id
    }), 200


@api_bp.route("/consent/<golden_id>", methods=["PUT"])
def update_consent(golden_id):
    profile = db.session.get(GoldenProfile, golden_id)

    if profile is None:
        return jsonify({
            "error": "Golden profile not found"
        }), 404

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Invalid JSON request body"
        }), 400

    purpose = data.get("purpose")
    granted = data.get("granted")
    source = data.get("source")

    if purpose not in ALLOWED_PURPOSES:
        return jsonify({
            "error": "Unknown consent purpose"
        }), 422

    if not isinstance(granted, bool):
        return jsonify({
            "error": "granted must be true or false"
        }), 400

    if source not in ALLOWED_SOURCES:
        return jsonify({
            "error": "Invalid consent source"
        }), 400

    consent = Consent(
        golden_id=golden_id,
        purpose=purpose,
        granted=granted,
        source=source
    )

    try:
        db.session.add(consent)
        db.session.commit()

    except Exception:
        db.session.rollback()
        return jsonify({
            "error": "Failed to update consent"
        }), 500

    return jsonify({
        "consent": consent.to_dict()
    }), 200