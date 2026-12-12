from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy.exc import DBAPIError

from api import create_app
from api.db_models import GoldenProfileModel, IdentityLinkModel, SourceRecordModel
from api.extensions import db

app = create_app()

G1 = UUID("00000000-0000-0000-0000-0000000000a1")
G2 = UUID("00000000-0000-0000-0000-0000000000a2")
G3 = UUID("00000000-0000-0000-0000-0000000000a3")
G4 = UUID("00000000-0000-0000-0000-0000000000a4")
G5 = UUID("00000000-0000-0000-0000-0000000000a5")
GHOST = UUID("00000000-0000-0000-0000-0000000000ff")       # never inserted
ALL_GOLDEN = [str(g) for g in (G1, G2, G3, G4, G5)]


def golden(gid, **over):
    values = dict(golden_id=str(gid), mobile="+919876543210", email="a@b.com",
                  name="ASHA NAIR", first_seen=date(2025, 1, 1), last_seen=date(2026, 11, 1),
                  total_spend_12m=Decimal("12000.00"), visits_12m=5,
                  favourite_category="Apparel")
    values.update(over)
    return GoldenProfileModel(**values)


def link(gid, source_id, **over):
    values = dict(golden_id=str(gid), source_system="pos", source_id=source_id,
                  match_rule="email", score=Decimal("1.000"),
                  linked_at=datetime(2026, 12, 2, 10, 0))
    values.update(over)
    return IdentityLinkModel(**values)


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
    IdentityLinkModel.query.filter(
        IdentityLinkModel.source_id.like("T2-%")).delete(synchronize_session=False)
    GoldenProfileModel.query.filter(
        GoldenProfileModel.golden_id.in_(ALL_GOLDEN)).delete(synchronize_session=False)
    SourceRecordModel.query.filter(
        SourceRecordModel.source_id.like("T2-%")).delete(synchronize_session=False)
    db.session.commit()


with app.app_context():
    clean()
    db.session.add_all([SourceRecordModel(source_system="pos", source_id="T2-1"),
                        SourceRecordModel(source_system="pos", source_id="T2-2")])
    db.session.commit()

    attempt("1. valid golden profile", golden(G1))
    attempt("2. golden, no mobile/email", golden(G2, mobile=None, email=None))
    attempt("3. golden mobile '98765'", golden(G3, mobile="98765"))
    attempt("4. golden visits -1", golden(G4, visits_12m=-1))
    attempt("5. first_seen after last_seen", golden(G5, first_seen=date(2026, 12, 1)))

    attempt("6. valid link", link(G1, "T2-1"))
    attempt("7. same record linked twice", link(G2, "T2-1"))
    attempt("8. link to missing golden", link(GHOST, "T2-2"))
    attempt("9. link to missing source", link(G1, "T2-NOPE"))
    attempt("10. match_rule 'name'", link(G1, "T2-2", match_rule="name"))
    attempt("11. score 1.5", link(G1, "T2-2", score=Decimal("1.500")))
    attempt("12. valid probabilistic link",
            link(G1, "T2-2", match_rule="probabilistic", score=Decimal("0.920")))

    try:
        db.session.delete(db.session.get(GoldenProfileModel, str(G1)))
        db.session.commit()
        print(f"{'13. delete golden with links':<34} deleted")
    except DBAPIError:
        db.session.rollback()
        print(f"{'13. delete golden with links':<34} rejected")
    db.session.expunge_all()

    g = db.session.get(GoldenProfileModel, str(G1)).to_record()
    print("14. round trip golden", g.golden_id == G1, g.total_spend_12m, g.name)
    l = db.session.get(IdentityLinkModel, ("pos", "T2-2")).to_record()
    print("15. round trip link", l.key, l.score, l.golden_id == G1)

    clean()
    print("Cleaned up.")