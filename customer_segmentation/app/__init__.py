"""Application factory."""
from __future__ import annotations

import os

from flask import Flask
from flask_cors import CORS

from app.config import CONFIG
from app.errors import register_error_handlers
from app.extensions import db, migrate


def create_app(config_name: str | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(CONFIG[config_name or os.getenv("APP_ENV", "development")])
    if not app.config.get("SQLALCHEMY_DATABASE_URI"):
        raise RuntimeError("DATABASE_URL is not set. Copy .env.example to .env and edit it.")

    db.init_app(app)
    migrate.init_app(app, db)
    CORS(app, resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}})

    from app import models  # noqa: F401  (so Flask-Migrate can see the tables)
    from api.routes import register_blueprints
    from app.cli import seed_demo

    register_blueprints(app)
    register_error_handlers(app)
    app.cli.add_command(seed_demo)
    return app
