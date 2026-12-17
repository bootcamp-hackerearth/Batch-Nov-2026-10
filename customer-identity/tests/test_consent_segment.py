import sqlite3
import pytest
from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError

from app import create_app
from app.extensions import db
from app.models import GoldenProfile, Consent, Segment


@event.listens_for(Engine, "connect")
def turn_on_foreign_keys(dbapi_connection, connection_record):
    # same helper as the last test file: SQLite ignores foreign keys unless switched on.
    
    if isinstance(dbapi_connection, sqlite3.Connection):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


@pytest.fixture
def app():
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


def make_golden():
    golden = GoldenProfile(name="RAVI KUMAR")
    db.session.add(golden)
    db.session.commit()
    return golden


def test_save_consent(app):
    golden = make_golden()
    db.session.add(Consent(golden_id=golden.golden_id, purpose="marketing_email",
                           granted=True, source="web"))
    db.session.commit()

    saved = Consent.query.first()
    assert saved.granted is True
    assert saved.changed_at is not None      # database filled the time


def test_consent_keeps_history(app):
    golden = make_golden()
    # first allowed, later withdrawn -> two rows, nothing overwritten
    db.session.add(Consent(golden_id=golden.golden_id, purpose="marketing_email",
                           granted=True, source="web"))
    db.session.commit()
    db.session.add(Consent(golden_id=golden.golden_id, purpose="marketing_email",
                           granted=False, source="call_centre"))
    db.session.commit()

    assert Consent.query.count() == 2
    latest = (Consent.query
              .filter_by(golden_id=golden.golden_id, purpose="marketing_email")
              .order_by(Consent.consent_id.desc())
              .first())
    assert latest.granted is False


def test_unknown_purpose_rejected(app):
    golden = make_golden()
    db.session.add(Consent(golden_id=golden.golden_id, purpose="telepathy",
                           granted=True, source="web"))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_unknown_source_rejected(app):
    golden = make_golden()
    db.session.add(Consent(golden_id=golden.golden_id, purpose="analytics",
                           granted=True, source="smoke_signal"))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_consent_for_missing_profile_rejected(app):
    db.session.add(Consent(golden_id="no-such-profile", purpose="analytics",
                           granted=True, source="app"))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_save_segment(app):
    rule = {"all": [{"field": "favourite_category", "op": "=", "value": "Apparel"}]}
    db.session.add(Segment(name="Apparel lovers", rule_json=rule, owner="analyst1"))
    db.session.commit()

    saved = Segment.query.first()
    assert len(saved.segment_id) == 36
    assert saved.rule_json == rule            # dict in, dict out
    assert saved.member_count == 0            # default
    assert saved.last_refreshed is None       # never refreshed yet


def test_negative_member_count_rejected(app):
    db.session.add(Segment(name="Bad", rule_json={"a": 1}, member_count=-5))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_segment_needs_a_name(app):
    db.session.add(Segment(rule_json={"a": 1}))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


# notes: tests for the consent and segment tables (temporary SQLite database)