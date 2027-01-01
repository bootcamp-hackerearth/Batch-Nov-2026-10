from flask import Flask

import config


def create_app(overrides=None):
    app = Flask(__name__)
    app.config.update(SECRET_KEY=config.SECRET_KEY, API_BASE_URL=config.API_BASE_URL)
    if overrides:
        app.config.update(overrides)         # used by the tests
    if not app.config.get("SECRET_KEY"):
        raise RuntimeError("SECRET_KEY is missing. Copy .env.example to .env and set it.")

    from ui.blueprints.main import main_bp
    from ui.blueprints.ingest import ingest_bp
    from ui.blueprints.review import review_bp
    from ui.blueprints.golden import golden_bp
    from ui.blueprints.segments import segments_bp
    from ui.blueprints.dashboard import dashboard_bp
    app.register_blueprint(main_bp)
    app.register_blueprint(ingest_bp)
    app.register_blueprint(review_bp)
    app.register_blueprint(golden_bp)
    app.register_blueprint(segments_bp)
    app.register_blueprint(dashboard_bp)

    return app