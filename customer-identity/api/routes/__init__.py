from api.routes.health import health_bp
from api.routes.ingest_routes import ingest_bp


def register_blueprints(app):
    app.register_blueprint(health_bp)
    app.register_blueprint(ingest_bp)