"""F-01 ingest. One small mapping per source system; the rest of the logic is shared."""
from __future__ import annotations

from flask import current_app

from app.extensions import db
from app.models import SourceRecord
from ingest.normalise import (age_band, normalise_email, normalise_mobile,
                              normalise_name)
from app.utils import utcnow

SOURCES = {
    "pos": {"id": "id", "mobile": "mobile", "verified_email": lambda row: False},
    "ecommerce": {"id": "account_id", "mobile": "phone",
                  "verified_email": lambda row: bool(row.get("email_verified", False))},
    "loyalty": {"id": "member_id", "mobile": "mobile", "verified_email": lambda row: False},
}


def parse_row(source: str, row) -> dict:
    """Turn one raw row into SourceRecord column values, or raise ValueError."""
    spec = SOURCES[source]
    if not isinstance(row, dict):
        raise ValueError("each record must be a JSON object")
    source_id = str(row.get(spec["id"], "")).strip()
    if not source_id:
        raise ValueError(f"missing {spec['id']}")
    try:
        spend = float(row.get("spend", 0) or 0)
        visits = int(row.get("visits", 0) or 0)
        band = age_band(row.get("age"))
    except (TypeError, ValueError):
        raise ValueError("spend, visits and age must be numbers") from None
    if spend < 0 or visits < 0:
        raise ValueError("spend and visits cannot be negative")
    return {
        "source_system": source,
        "source_id": source_id,
        "mobile_norm": normalise_mobile(row.get(spec["mobile"]), current_app.config["DEFAULT_COUNTRY_CODE"]),
        "email_norm": normalise_email(row.get("email")),
        "email_verified": spec["verified_email"](row),
        "mobile_verified": bool(row.get("mobile_verified", False)),
        "name_norm": normalise_name(row.get("name")),
        "postcode": str(row.get("postcode", "")).strip(),
        "spend": spend,
        "visits": visits,
        "category": row.get("category") or None,
        "age_band": band,
        "loaded_at": utcnow(),
    }


def ingest_batch(source: str, rows: list) -> tuple[int, list[dict]]:
    """Insert or update records. Returns (loaded_count, errors)."""
    loaded, errors, pending = 0, [], {}
    for index, row in enumerate(rows):
        try:
            data = parse_row(source, row)
        except ValueError as e:
            errors.append({"index": index, "error": str(e)})
            continue
        key = data["source_id"]
        record = pending.get(key) or db.session.get(SourceRecord, (source, key))
        if record is None:
            record = SourceRecord(**data)
            db.session.add(record)
        else:
            for column, value in data.items():
                setattr(record, column, value)
        pending[key] = record
        loaded += 1
    return loaded, errors
