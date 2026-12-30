from flask import Flask
from config import Config
from app.database import db, migrate
from flask_cors import CORS


def create_app(test_config=None):
    app = Flask(__name__)
    CORS(app, resources={r"/api/*": {"origins": "http://127.0.0.1:5001"}})

    app.config.from_object(Config)

    if test_config:
        app.config.update(test_config)

    db.init_app(app)

    from app.models import (
        SourceRecord,
        GoldenProfile,
        IdentityLink,
        Consent,
        Segment,
        SegmentExport,
        MergeAudit,
        ReviewQueue
    )

    migrate.init_app(app, db)

    # from app.api import api
    # app.register_blueprint(api, url_prefix="/api/v1")
    from app.api import api_bp
    app.register_blueprint(api_bp, url_prefix="/api/v1")

    return app