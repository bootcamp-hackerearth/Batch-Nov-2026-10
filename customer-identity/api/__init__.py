from flask import Flask

from api.errors import register_error_handlers
from api.extensions import db
from api.settings import DevelopmentConfig


def create_app(config_class=DevelopmentConfig):
    app = Flask(__name__)
    app.config.from_object(config_class)

    if not app.config.get("SQLALCHEMY_DATABASE_URI"):
        raise RuntimeError("Database URL is missing. Add it to .env (see .env.example).")

    db.init_app(app)
    register_error_handlers(app)

    from api import db_models  # noqa: F401  (loading this registers the tables)
    from api.routes import register_blueprints
    register_blueprints(app)

    return app