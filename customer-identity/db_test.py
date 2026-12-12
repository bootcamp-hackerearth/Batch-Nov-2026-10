from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy.exc import DBAPIError

from api import create_app
from api.db_models import ConsentModel, GoldenProfileModel, SegmentModel
from api.extensions import db

app = create_app()

G1 = UUID("00000000-0000-0000-0000-0000000000b1")
GHOST = UUID("00000000-0000-0000-0000-0000000000fe")       # never inserted
S1 = UUID("00000000-0000-0000-0000-0000000000c1")
S2 = UUID("00000000-0000-0000-0000-0000000000c2")
S3 = UUID("00000000-0000-0000-0000-0000000000c3")
S4 = UUID("00000000-0000-0000-0000-0000000000c4")
WHEN = datetime(2026, 12, 2, 10, 0)
RULE = {"all": [{"field": "total_spend_12m", "op": ">=", "value": 10000},
                {"field": "consent.marketing_email", "op": "=", "value": True}]}


def consent(gid, **over):
    values = dict(golden_id=str(gid), purpose="marketing_email", granted=True,
                  source="web", changed_at=WHEN)
    values.update(over)
    return ConsentModel(**values)


def segment(sid, **over):
    values = dict(segment_id=str(sid), name="T3-big spenders", rule_json=RULE,
                  owner="analyst1", last_refreshed=WHEN, member_count=0)
    values.update(over)
    return SegmentModel(**values)


def attempt(label, row):
    """Try to insert one row and say whether MySQL accepted it."""
    try:
        db.session.add(row)
        db.session.commit()
        print(f"{label:<34} inserted")
    except DBAPIError:
        db.session.rollback()
        print(f"{label:<34} rejected")
    finally:
        db.session.expunge_all()


def clean():
    ConsentModel.query.filter(
        ConsentModel.golden_id == str(G1)).delete(synchronize_session=False)
    SegmentModel.query.filter(
        SegmentModel.name.like("T3-%")).delete(synchronize_session=False)
    GoldenProfileModel.query.filter(
        GoldenProfileModel.golden_id == str(G1)).delete(synchronize_session=False)
    db.session.commit()


with app.app_context():
    clean()
    db.session.add(GoldenProfileModel(
        golden_id=str(G1), mobile=None, email=None, name="ASHA NAIR",
        first_seen=date(2025, 1, 1), last_seen=date(2026, 11, 1),
        total_spend_12m=Decimal("12000.00"), visits_12m=5, favourite_category="Apparel"))
    db.session.commit()

    attempt("1. valid consent", consent(G1))
    attempt("2. second change, same time", consent(G1, granted=False))
    attempt("3. purpose 'marketing_fax'", consent(G1, purpose="marketing_fax"))
    attempt("4. source 'sms'", consent(G1, source="sms"))
    attempt("5. consent, missing golden", consent(GHOST))

    attempt("6. valid segment", segment(S1))
    attempt("7. member_count -1", segment(S2, member_count=-1))
    attempt("8. rule_json is a list", segment(S3, rule_json=[1, 2]))
    attempt("9. segment without name", segment(S4, name=None))

    try:
        db.session.delete(db.session.get(GoldenProfileModel, str(G1)))
        db.session.commit()
        print(f"{'10. delete golden with consent':<34} deleted")
    except DBAPIError:
        db.session.rollback()
        print(f"{'10. delete golden with consent':<34} rejected")
    db.session.expunge_all()

    latest = (ConsentModel.query.filter_by(golden_id=str(G1), purpose="marketing_email")
              .order_by(ConsentModel.id.desc()).first().to_record())
    print("11. latest consent", latest.purpose, latest.granted, latest.source)
    seg = db.session.get(SegmentModel, str(S1)).to_record()
    print("12. round trip segment", seg.segment_id == S1, seg.rule_json == RULE, seg.owner)

    clean()
    print("Cleaned up.")