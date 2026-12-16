import json
from flask import request, jsonify
from app.api import api_bp
from app.database import db
from app.models import SourceRecord


ALLOWED_SOURCES = {"pos", "ecommerce", "loyalty"}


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

    return SourceRecord(
        source_system=source,
        source_id=str(source_id),
        mobile_norm=mobile,
        email_norm=email,
        email_verified=email_verified,
        name_norm=name,
        postcode=data.get("postcode")
    )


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

    try:
        for line_number, line in enumerate(raw_data.splitlines(), start=1):
            if not line.strip():
                continue

            try:
                data = json.loads(line)

                if not isinstance(data, dict):
                    raise ValueError("Each line must contain a JSON object")

                record = normalize_record(source, data)

                db.session.merge(record)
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
        "reasons": reasons
    }), 200