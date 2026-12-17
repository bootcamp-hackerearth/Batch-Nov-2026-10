"""API route registration."""
from . import consent_routes, golden_routes, health, ingest_routes, review_routes, segment_routes


def register_blueprints(app) -> None:
    for module in (health, ingest_routes, review_routes, golden_routes,
                   consent_routes, segment_routes):
        app.register_blueprint(module.bp, url_prefix="/api/v1")
