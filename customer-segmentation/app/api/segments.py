import csv
import os
import uuid

from datetime import datetime, timezone
from flask import request, jsonify

from app.api import api_bp
from app.database import db
from app.models import (
    Segment,
    SegmentExport,
    GoldenProfile,
    Consent
)
from app.services.segment_service import (
    validate_rule,
    get_matching_profiles
)


PURPOSES = {
    "email": "marketing_email",
    "sms": "marketing_sms",
    "whatsapp": "marketing_whatsapp"
}


@api_bp.route("/segments", methods=["POST"])
def create_segment():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Invalid JSON body"}), 400

    name = data.get("name")
    rule = data.get("rule_json")

    if not isinstance(name, str) or not name.strip():
        return jsonify({"error": "Segment name is required"}), 422

    if not validate_rule(rule):
        return jsonify({"error": "Invalid segment rule"}), 422

    profiles = get_matching_profiles(rule)

    segment = Segment(
        name=name.strip(),
        rule_json=rule,
        owner=data.get("owner", "system"),
        member_count=len(profiles),
        last_refreshed=datetime.now(timezone.utc)
    )

    try:
        db.session.add(segment)
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"error": "Could not create segment"}), 500

    samples = [
        profile.to_dict()
        for profile in profiles[:5]
    ]

    return jsonify({
        "segment_id": segment.segment_id,
        "member_count": segment.member_count,
        "samples": samples
    }), 201


@api_bp.route("/segments/<segment_id>/export", methods=["POST"])
def export_segment(segment_id):
    segment = db.session.get(Segment, segment_id)

    if segment is None:
        return jsonify({"error": "Segment not found"}), 404

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Invalid JSON body"}), 400

    channel = data.get("channel")

    if channel not in PURPOSES:
        return jsonify({"error": "Invalid export channel"}), 422

    purpose = PURPOSES[channel]

    profiles = get_matching_profiles(segment.rule_json)
    latest_consent = (
        db.session.query(
            Consent.golden_id,
            db.func.max(Consent.changed_at).label("latest_changed_at")
        )
        .filter(Consent.purpose == purpose)
        .group_by(Consent.golden_id)
        .subquery()
    )

    consented_ids = {
        row[0]
        for row in (
            db.session.query(Consent.golden_id)
            .join(
                latest_consent,
                (Consent.golden_id == latest_consent.c.golden_id)
                & (Consent.changed_at == latest_consent.c.latest_changed_at)
            )
            .filter(
                Consent.purpose == purpose,
                Consent.granted.is_(True)
            )
            .all()
        )
    }

    eligible_profiles = [
        profile
        for profile in profiles
        if profile.golden_id in consented_ids
    ]

    

    for profile in profiles:
        latest_consent = (
            Consent.query
            .filter_by(
                golden_id=profile.golden_id,
                purpose=purpose
            )
            .order_by(Consent.changed_at.desc())
            .first()
        )

        if latest_consent and latest_consent.granted:
            eligible_profiles.append(profile)

    if not eligible_profiles:
        return jsonify({
            "error": "No customers have valid consent for this channel"
        }), 422

    export_id = str(uuid.uuid4())

    export_directory = "exports"
    os.makedirs(export_directory, exist_ok=True)

    file_path = os.path.join(
        export_directory,
        f"{export_id}.csv"
    )

    try:
        with open(file_path, "w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)

            writer.writerow(["golden_id", "channel"])

            for profile in eligible_profiles:
                writer.writerow([
                    profile.golden_id,
                    channel
                ])

        export_record = SegmentExport(
            export_id=export_id,
            segment_id=segment.segment_id,
            channel=channel,
            count=len(eligible_profiles)
        )

        db.session.add(export_record)
        db.session.commit()

    except Exception:
        db.session.rollback()

        if os.path.exists(file_path):
            os.remove(file_path)

        return jsonify({"error": "Export failed"}), 500

    return jsonify({
        "export_id": export_id,
        "count": len(eligible_profiles)
    }), 202