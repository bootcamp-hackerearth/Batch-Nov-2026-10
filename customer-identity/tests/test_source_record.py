import pytest
from sqlalchemy.exc import IntegrityError

from app import create_app
from app.extensions import db
from app.models import SourceRecord


@pytest.fixture
def app():
    app = create_app("testing")
    with app.app_context():
        db.create_all()      # build the tables from the model
        yield app
        db.session.remove()
        db.drop_all()        # clean up after each test


def test_health_route(app):
    response = app.test_client().get("/api/v1/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_save_and_read_record(app):
    record = SourceRecord(
        source_system="pos",
        source_id="1001",
        mobile_norm="+919876543210",
        email_norm="ravi@example.com",
        name_norm="RAVI KUMAR",
        postcode="628001",
    )
    db.session.add(record)
    db.session.commit()

    saved = db.session.get(SourceRecord, ("pos", "1001"))
    assert saved.name_norm == "RAVI KUMAR"
    assert saved.email_verified is False    # default value worked
    assert saved.loaded_at is not None      # database filled the time


def test_same_id_allowed_in_different_sources(app):
    # "1001" in pos and "1001" in ecom are two different customers' rows
    db.session.add(SourceRecord(source_system="pos", source_id="1001"))
    db.session.add(SourceRecord(source_system="ecom", source_id="1001"))
    db.session.commit()
    assert SourceRecord.query.count() == 2


def test_duplicate_primary_key_rejected(app):
    db.session.add(SourceRecord(source_system="pos", source_id="1001"))
    db.session.commit()

    db.session.add(SourceRecord(source_system="pos", source_id="1001"))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_unknown_source_system_rejected(app):
    db.session.add(SourceRecord(source_system="whatsapp", source_id="1"))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()

# tests build a temporary in-memory database, so no MySQL is touched.