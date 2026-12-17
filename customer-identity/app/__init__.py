import os
from flask import Flask, jsonify

from app.config import config_by_name
from app.extensions import db, cors
from app.api import register_blueprints
from app.utils.errors import register_error_handlers


def create_app(config_name=None):
    # pick the mode from .env, default to development
    if config_name is None:
        config_name = os.getenv("FLASK_CONFIG", "development")

    app = Flask(__name__)
    app.config.from_object(config_by_name[config_name])

    db.init_app(app)

    # CORS only for /api/... routes, only for my listed websites, only the methods I use
    cors.init_app(
        app,
        resources={
            r"/api/*": {
                "origins": app.config["CORS_ORIGINS"],
                "methods": ["GET", "POST", "PUT", "DELETE"],
            }
        },
    )

    # importing models so SQLAlchemy knows about all the tables
    from app import models  # noqa: F401

    register_blueprints(app)
    register_error_handlers(app)     # all errors now come back as JSON

    @app.route("/", methods=["GET"])
    def home():
        return jsonify({"service": "customer-identity", "status": "running"}), 200

    return app


# APP FACTORY = function that builds and returns the Flask app