import json

from flask import Blueprint, current_app, jsonify, request

from app.extensions import db
from app.services.normalise import ALLOWED_SOURCES, clean_record
from app.services.matching import save_and_link
from app.utils.errors import ApiError

ingest_bp = Blueprint("ingest", __name__)


@ingest_bp.route("/ingest/<source>", methods=["POST"])
def ingest(source):
    # TDD: 400 if the source is unknown
    if source not in ALLOWED_SOURCES:
        raise ApiError(
            f"unknown source '{source}'. Allowed: " + ", ".join(ALLOWED_SOURCES), 400
        )

    body = request.get_data(as_text=True)
    default_country_code = current_app.config["DEFAULT_COUNTRY_CODE"]
    loaded = 0
    reasons = []

    try:
        for line_number, line in enumerate(body.splitlines(), start=1):
            if not line.strip():
                continue                      # skip empty lines

            # bad lines are rejected with a reason; good lines still go through
            try:
                raw = json.loads(line)
                cleaned = clean_record(source, raw, default_country_code)
            except json.JSONDecodeError:
                reasons.append({"line": line_number, "error": "line is not valid JSON"})
                continue
            except ValueError as error:
                reasons.append({"line": line_number, "error": str(error)})
                continue

            save_and_link(cleaned)
            loaded += 1

        # one commit for the whole batch: it is saved together or not at all
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return jsonify({"loaded": loaded, "rejected": len(reasons), "reasons": reasons}), 200


# thin API layer: read the request, call the services, build the response.
# Body format is NDJSON = one JSON record per line.