from flask import Blueprint, jsonify


api_bp = Blueprint("api", __name__, url_prefix="/api/v1")


@api_bp.route("/health", methods=["GET"])
def health():
    # 200 = OK
    return jsonify({"status": "ok"}), 200


def register_blueprints(app):
# the one place where counters are opened.
    app.register_blueprint(api_bp)


# Blueprint = one department counter of the API, kept outside app/__init__.py
# Every route in this blueprint automatically starts with /api/v1