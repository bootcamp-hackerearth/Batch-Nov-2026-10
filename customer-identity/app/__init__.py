import os
from flask import Flask, jsonify

from app.config import config_by_name, missing_settings
from app.extensions import db, cors, migrate
from app.api import register_blueprints
from app.utils.errors import register_error_handlers


def create_app(config_name=None):
    # pick the mode from .env, default to development
    if config_name is None:
        config_name = os.getenv("FLASK_CONFIG", "development")

    app = Flask(__name__)
    app.config.from_object(config_by_name[config_name])

    # refuse to start when a required setting is missing 
    if config_name != "testing":
        missing = missing_settings(app.config)
        if missing:
            raise RuntimeError(
                "Missing setting(s) in .env: " + ", ".join(missing)
                + ". Copy .env.example to .env and fill them in."
            )

    db.init_app(app)
    migrate.init_app(app, db)  # connects Flask-Migrate to the app & db


    cors.init_app(
        app,
        resources={
            r"/api/*": {
                "origins": app.config["CORS_ORIGINS"],
                "methods": ["GET", "POST", "PUT", "DELETE"],
            }
        },
    )

    # importing models
    from app import models 

    register_blueprints(app)
    register_error_handlers(app)

    @app.route("/", methods=["GET"])
    def home():
        return jsonify({"service": "customer-identity", "status": "running"}), 200

    return app


# APP FACTORY = function that builds and returns the Flask app