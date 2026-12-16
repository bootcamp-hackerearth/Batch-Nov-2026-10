from flask import Flask
from app.database import db


def create_app():
    app = Flask(__name__)

    app.config["SQLALCHEMY_DATABASE_URI"] = (
        "mysql+pymysql://root:maxpayne@localhost/customer_segmentation"
    )

    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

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

    from app.api import api_bp

    app.register_blueprint(api_bp, url_prefix="/api/v1")

    with app.app_context():
        db.create_all()

    return app