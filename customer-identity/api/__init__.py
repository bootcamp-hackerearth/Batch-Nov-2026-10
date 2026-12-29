from flask import Flask
from flask_cors import CORS

from api.errors import register_error_handlers
from api.extensions import db, migrate
from api.settings import DevelopmentConfig


def create_app(config_class=DevelopmentConfig):
    app = Flask(__name__)
    app.config.from_object(config_class)

    if not app.config.get("SQLALCHEMY_DATABASE_URI"):
        raise RuntimeError("Database URL is missing. Add DATABASE_URL (and TEST_DATABASE_URL "
                           "for the tests) to .env (see .env.example).")
    if not app.config.get("SECRET_KEY"):
        raise RuntimeError("SECRET_KEY is missing. Add it to .env (see .env.example).")

    db.init_app(app)
    migrate.init_app(app, db)
    register_error_handlers(app)

    # The web client runs at another address, so the browser only lets it call this API
    # if that address is listed in CORS_ORIGINS.
    if app.config["CORS_ORIGINS"]:
        CORS(app, resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}})

    from api import db_models  # noqa: F401  (loading this registers the tables)
    from api.routes import register_blueprints
    register_blueprints(app)

    return app