from flask import Flask

import config
from api.extensions import db


def create_app():
    app = Flask(__name__)

    if not config.DATABASE_URL:
        raise RuntimeError("DATABASE_URL is missing. Add it to .env (see .env.example).")
    app.config["SQLALCHEMY_DATABASE_URI"] = config.DATABASE_URL
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    db.init_app(app)

    from api import db_models  # noqa: F401  (loading this registers the tables)

    return app