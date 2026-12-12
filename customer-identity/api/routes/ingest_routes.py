import json

from flask import Blueprint, jsonify, request

from api.clock import now_ist
from api.services.ingest_service import ingest_records
from ingest.normalise import SOURCE_FIELDS

ingest_bp = Blueprint("ingest", __name__, url_prefix="/api/v1")


def parse_ndjson(text: str):
    """Split an NDJSON body into rows. Lines that are not JSON objects are reported, not fatal."""
    rows, bad = [], []
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            bad.append({"source_id": None, "reason": f"line {number}: not valid JSON"})
            continue
        if not isinstance(row, dict):
            bad.append({"source_id": None, "reason": f"line {number}: not a JSON object"})
            continue
        rows.append(row)
    return rows, bad


@ingest_bp.post("/ingest/<source>")
def ingest(source):
    if source not in SOURCE_FIELDS:
        return jsonify({"error": f"unknown source '{source}'"}), 400      # TDD: 400
    rows, bad_lines = parse_ndjson(request.get_data(as_text=True))
    result = ingest_records(source, rows, now_ist())
    result["rejected"] += len(bad_lines)
    result["reasons"] = bad_lines + result["reasons"]
    return jsonify(result), 200