from flask import Flask
from app.database import db


def create_app(test_config=None):
    app = Flask(__name__)

    app.config.update({
        "SQLALCHEMY_DATABASE_URI": "mysql+pymysql://root:maxpayne@localhost/customer_segmentation",
        "SQLALCHEMY_TRACK_MODIFICATIONS": False,
        "SECRET_KEY": "your-secret-key"
    })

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

    from app.api import api
    app.register_blueprint(api, url_prefix="/api/v1")

    with app.app_context():
        db.create_all()

    return app