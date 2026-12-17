import os
from flask import Flask, jsonify

from app.config import config_by_name
from app.extensions import db


def create_app(config_name=None):
    # pick the mode from .env, default to development
    if config_name is None:
        config_name = os.getenv("FLASK_CONFIG", "development")

    app = Flask(__name__)
    app.config.from_object(config_by_name[config_name])

    db.init_app(app)

    # importing models here so SQLAlchemy knows the tables exist
    from app import models  # noqa: F401

    @app.route("/", methods=["GET"])
    def home():
        return jsonify({"service": "customer-identity", "status": "running"}), 200

    @app.route("/api/v1/health", methods=["GET"])
    def health():
        # 200 = OK status code
        return jsonify({"status": "ok"}), 200

    return app


# APP FACTORY - a function that builds and returns the Flask app