from flask import Blueprint, jsonify

from app.api.ingest import ingest_bp
from app.api.review_queue import review_bp
from app.api.golden import golden_bp
from app.api.consent import consent_bp
from app.api.segments import segments_bp

api_bp = Blueprint("api", __name__, url_prefix="/api/v1")


@api_bp.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"}), 200


def register_blueprints(app):
    # note: the one place where counters are opened. One line per blueprint.

    app.register_blueprint(api_bp)
    app.register_blueprint(ingest_bp, url_prefix="/api/v1")
    app.register_blueprint(review_bp, url_prefix="/api/v1")
    app.register_blueprint(golden_bp, url_prefix="/api/v1")
    app.register_blueprint(consent_bp, url_prefix="/api/v1")
    app.register_blueprint(segments_bp, url_prefix="/api/v1")


# Blueprint = one department counter of the API.
# Every route registered here automatically starts with /api/v1