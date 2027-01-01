from api.routes.consent_routes import consent_bp
from api.routes.golden_routes import golden_bp
from api.routes.health import health_bp
from api.routes.ingest_routes import ingest_bp
from api.routes.review_routes import review_bp
from api.routes.sales_routes import sales_bp
from api.routes.segment_routes import segment_bp
from api.routes.stats_routes import stats_bp


def register_blueprints(app):
    app.register_blueprint(health_bp)
    app.register_blueprint(ingest_bp)
    app.register_blueprint(review_bp)
    app.register_blueprint(golden_bp)
    app.register_blueprint(consent_bp)
    app.register_blueprint(segment_bp)
    app.register_blueprint(sales_bp)
    app.register_blueprint(stats_bp)