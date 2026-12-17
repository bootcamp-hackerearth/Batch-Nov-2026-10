import sqlite3
import pytest
from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError

from app import create_app
from app.extensions import db
from app.models import SourceRecord, GoldenProfile, IdentityLink


@event.listens_for(Engine, "connect")
def turn_on_foreign_keys(dbapi_connection, connection_record):
    # only for SQLite (tests); MySQL enforces foreign keys by default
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


def make_source(source_system="pos", source_id="1001"):
    # saves one raw record and returns it
    record = SourceRecord(source_system=source_system, source_id=source_id)
    db.session.add(record)
    db.session.commit()
    return record


def make_golden():
    # saves one golden profile and returns it
    golden = GoldenProfile(name="RAVI KUMAR")
    db.session.add(golden)
    db.session.commit()
    return golden


def test_health_route_now_in_blueprint(app):
    response = app.test_client().get("/api/v1/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_golden_profile_gets_uuid_and_defaults(app):
    golden = make_golden()
    assert len(golden.golden_id) == 36          # uuid text length
    assert float(golden.total_spend_12m) == 0.0  # default
    assert golden.visits_12m == 0                # default


def test_save_valid_link(app):
    make_source("pos", "1001")
    golden = make_golden()

    link = IdentityLink(
        golden_id=golden.golden_id,
        source_system="pos",
        source_id="1001",
        match_rule="email",
        score=1.0,
    )
    db.session.add(link)
    db.session.commit()

    saved = db.session.get(IdentityLink, ("pos", "1001"))
    assert saved.golden_id == golden.golden_id
    assert float(saved.score) == 1.0
    assert saved.linked_at is not None


def test_source_record_cannot_link_to_two_golden_profiles(app):
    make_source("pos", "1001")
    first = make_golden()
    second = make_golden()

    db.session.add(IdentityLink(golden_id=first.golden_id, source_system="pos",
                                source_id="1001", match_rule="mobile", score=1.0))
    db.session.commit()

    # same (source_system, source_id) again -> primary key clash
    db.session.add(IdentityLink(golden_id=second.golden_id, source_system="pos",
                                source_id="1001", match_rule="mobile", score=1.0))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_unknown_match_rule_rejected(app):
    make_source()
    golden = make_golden()
    db.session.add(IdentityLink(golden_id=golden.golden_id, source_system="pos",
                                source_id="1001", match_rule="guess", score=0.5))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_score_above_one_rejected(app):
    make_source()
    golden = make_golden()
    db.session.add(IdentityLink(golden_id=golden.golden_id, source_system="pos",
                                source_id="1001", match_rule="probabilistic", score=1.5))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_link_to_missing_golden_profile_rejected(app):
    make_source()
    db.session.add(IdentityLink(golden_id="not-a-real-id", source_system="pos",
                                source_id="1001", match_rule="email", score=1.0))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_link_to_missing_source_record_rejected(app):
    golden = make_golden()
    # no source_record 'pos:9999' exists
    db.session.add(IdentityLink(golden_id=golden.golden_id, source_system="pos",
                                source_id="9999", match_rule="email", score=1.0))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


# notes: tests for golden_profile and identity_link using the temporary SQLite database.
# SQLite ignores foreign keys unless I switch them on, so the first block does that.