from flask import Blueprint, jsonify

from api.services.stats_service import dashboard_stats

stats_bp = Blueprint("stats", __name__, url_prefix="/api/v1")


@stats_bp.get("/stats")
def stats():
    return jsonify(dashboard_stats()), 200