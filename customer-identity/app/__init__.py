import os
from flask import Flask, jsonify

from app.config import config_by_name
from app.extensions import db
from app.api import register_blueprints


def create_app(config_name=None):
    # pick the mode from .env, default to development
    if config_name is None:
        config_name = os.getenv("FLASK_CONFIG", "development")

    app = Flask(__name__)
    app.config.from_object(config_by_name[config_name])

    db.init_app(app)

# importing models so SQLAlchemy knows about all the tables
    from app import models  # noqa: F401

# open all blueprint counters
    register_blueprints(app)

    @app.route("/", methods=["GET"])
    def home():
        return jsonify({"service": "customer-identity", "status": "running"}), 200

    return app


# APP FACTORY = a function that builds and returns the Flask app