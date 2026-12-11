from sqlalchemy.exc import DBAPIError

from api import create_app
from api.db_models import SourceRecordModel
from api.extensions import db

app = create_app()


def attempt(label, **fields):
    """Try to insert one row and say whether MySQL accepted it."""
    values = dict(source_system="pos", source_id="TEST-1", email_verified=False)
    values.update(fields)
    try:
        db.session.add(SourceRecordModel(**values))
        db.session.commit()
        print(f"{label:<28} inserted")
    except DBAPIError:
        db.session.rollback()
        print(f"{label:<28} rejected")


def clean():
    SourceRecordModel.query.filter(
        SourceRecordModel.source_id.like("TEST-%")).delete(synchronize_session=False)
    db.session.commit()


with app.app_context():
    clean()
    attempt("1. valid row", mobile_norm="+919876543210", email_norm="a@b.com",
            name_norm="ASHA NAIR", postcode="670101")
    attempt("2. duplicate key")
    attempt("3. same id, other system", source_system="ecom")
    attempt("4. system 'web'", source_system="web", source_id="TEST-2")
    attempt("5. mobile '98765'", source_id="TEST-3", mobile_norm="98765")
    attempt("6. email 'A@B.COM'", source_id="TEST-4", email_norm="A@B.COM")
    attempt("7. name 'asha nair'", source_id="TEST-5", name_norm="asha nair")

    row = db.session.get(SourceRecordModel, ("pos", "TEST-1"))
    record = row.to_record()
    print("8. round trip", record.key, record.loaded_at is not None, record.email_norm)
    clean()
    print("Cleaned up.")