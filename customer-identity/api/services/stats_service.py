from sqlalchemy import func

from api.db_models import (ConsentModel, GoldenProfileModel, IdentityLinkModel,
                           ReviewQueueModel, SegmentModel, SourceRecordModel)
from api.extensions import db

SOURCES = ("pos", "ecom", "loyalty")


def dashboard_stats() -> dict:
    by_source = dict(db.session.query(SourceRecordModel.source_system, func.count())
                     .group_by(SourceRecordModel.source_system).all())

    multi_record_profiles = (db.session.query(IdentityLinkModel.golden_id)
                             .group_by(IdentityLinkModel.golden_id)
                             .having(func.count() >= 2).count())

    # the latest consent change for each customer and purpose (highest id wins)
    latest = (db.session.query(ConsentModel.golden_id, ConsentModel.purpose,
                               func.max(ConsentModel.id).label("max_id"))
              .group_by(ConsentModel.golden_id, ConsentModel.purpose).subquery())
    email_granted = (db.session.query(ConsentModel.golden_id)
                     .join(latest, ConsentModel.id == latest.c.max_id)
                     .filter(ConsentModel.purpose == "marketing_email",
                             ConsentModel.granted.is_(True))
                     .count())

    return {
        "records": {"total": sum(by_source.values()),
                    "by_source": {s: by_source.get(s, 0) for s in SOURCES}},
        "links": {"total": db.session.query(func.count()).select_from(IdentityLinkModel).scalar()},
        "profiles": {"total": GoldenProfileModel.query.count(),
                     "merged": multi_record_profiles},
        "consent": {"marketing_email_granted": email_granted},
        "review": {"open": ReviewQueueModel.query.filter_by(status="open").count()},
        "segments": {"total": SegmentModel.query.count()},
    }