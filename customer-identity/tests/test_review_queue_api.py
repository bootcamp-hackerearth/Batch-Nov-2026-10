import json
import sqlite3

import pytest
from sqlalchemy import event, func, select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError

from app import create_app
from app.extensions import db
from app.models import (
    SourceRecord, GoldenProfile, IdentityLink, MergeAudit, Consent, ReviewQueue,
)
from app.utils.validators import validate_decision_data


@event.listens_for(Engine, "connect")
def turn_on_foreign_keys(dbapi_connection, connection_record):
    
    # SQLite ignores foreign keys unless switched on (MySQL enforces them by default)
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


@pytest.fixture
def client(app):
    return app.test_client()


def count(model):
    return db.session.scalar(select(func.count()).select_from(model))


def post_lines(client, source, lines):
    body = "\n".join(l if isinstance(l, str) else json.dumps(l) for l in lines)
    return client.post(f"/api/v1/ingest/{source}", data=body,
                       content_type="application/x-ndjson")


def make_review_pair(client, new_extra=None):

    # R1 exists, R2 looks like R1 (same postcode, near-same name) -> goes to the tray
    new_record = {"source_id": "R2", "name": "Ravi Kumarr", "postcode": "628001"}
    new_record.update(new_extra or {})
    post_lines(client, "pos", [{"source_id": "R1", "name": "Ravi Kumar", "postcode": "628001"}])
    post_lines(client, "pos", [new_record])
    return client.get("/api/v1/review-queue").get_json()[0]


def decide(client, review_id, decision="merge", reviewer="priya"):
    return client.post(f"/api/v1/review-queue/{review_id}/decision",
                       json={"decision": decision, "reviewer": reviewer})



# ---------- table rules ----------

def make_two_sources():
    db.session.add(SourceRecord(source_system="pos", source_id="A"))
    db.session.add(SourceRecord(source_system="pos", source_id="B"))
    db.session.commit()


def test_review_row_defaults(app):
    make_two_sources()
    db.session.add(ReviewQueue(source_system_a="pos", source_id_a="A",
                               source_system_b="pos", source_id_b="B", score=0.8))
    db.session.commit()
    saved = db.session.scalars(select(ReviewQueue)).one()
    assert saved.status == "open"
    assert len(saved.review_id) == 36
    assert saved.decided_at is None


def test_same_pair_cannot_be_queued_twice(app):
    make_two_sources()
    for _ in range(2):
        db.session.add(ReviewQueue(source_system_a="pos", source_id_a="A",
                                   source_system_b="pos", source_id_b="B", score=0.8))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_record_cannot_be_compared_with_itself(app):
    make_two_sources()
    db.session.add(ReviewQueue(source_system_a="pos", source_id_a="A",
                               source_system_b="pos", source_id_b="A", score=0.8))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_unknown_status_rejected(app):
    make_two_sources()
    db.session.add(ReviewQueue(source_system_a="pos", source_id_a="A",
                               source_system_b="pos", source_id_b="B",
                               score=0.8, status="maybe"))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()



# ---------- validator ----------

def test_valid_decision_has_no_errors():
    assert validate_decision_data({"decision": "merge", "reviewer": "priya"}) == {}


def test_bad_decision_reported():
    errors = validate_decision_data({"decision": "maybe", "reviewer": "priya"})
    assert "merge" in errors["decision"]


def test_reviewer_required_and_limited():
    assert "reviewer" in validate_decision_data({"decision": "merge"})
    assert "reviewer" in validate_decision_data({"decision": "merge", "reviewer": "x" * 101})



# ---------- GET /review-queue ----------

def test_empty_queue_returns_empty_list(client):
    response = client.get("/api/v1/review-queue")
    assert response.status_code == 200
    assert response.get_json() == []


def test_probable_match_appears_in_queue(client):
    item = make_review_pair(client)
    assert len(item["id"]) == 36
    assert item["pair"]["new"] == {"source_system": "pos", "source_id": "R2"}
    assert item["pair"]["existing"] == {"source_system": "pos", "source_id": "R1"}
    assert 0.70 <= item["score"] < 0.90
    assert item["fields"]["name_norm"] == {"new": "RAVI KUMARR", "existing": "RAVI KUMAR"}
    assert item["fields"]["postcode"] == {"new": "628001", "existing": "628001"}


def test_sure_match_is_not_queued(client):
    post_lines(client, "pos", [{"source_id": "R1", "email": "a@x.com", "email_verified": True}])
    post_lines(client, "ecom", [{"account_id": "E1", "email": "a@x.com", "email_verified": True}])
    assert client.get("/api/v1/review-queue").get_json() == []


def test_reloading_a_record_does_not_queue_it_again(client):
    make_review_pair(client)
    post_lines(client, "pos", [{"source_id": "R2", "name": "Ravi Kumarr", "postcode": "628001"}])
    assert len(client.get("/api/v1/review-queue").get_json()) == 1



# ---------- POST decision ----------

def test_merge_decision(client):
    item = make_review_pair(client)
    assert count(GoldenProfile) == 2

    response = decide(client, item["id"], "merge", "priya")
    assert response.status_code == 200
    assert response.get_json() == {"status": "merged"}

    # one profile left, both records pinned to it
    assert count(GoldenProfile) == 1
    golden = db.session.scalars(select(GoldenProfile)).one()
    links = db.session.scalars(select(IdentityLink)).all()
    assert {l.golden_id for l in links} == {golden.golden_id}
    assert db.session.get(IdentityLink, ("pos", "R2")).match_rule == "probabilistic"

    # audit row names the reviewer and the moved record
    audit = db.session.scalars(select(MergeAudit)).one()
    assert audit.action == "merge"
    assert audit.performed_by == "priya"
    assert audit.source_refs == [{"source_system": "pos", "source_id": "R2"}]

    # item has left the tray and is stamped
    assert client.get("/api/v1/review-queue").get_json() == []
    review = db.session.get(ReviewQueue, item["id"])
    assert review.status == "merged"
    assert review.decided_by == "priya"
    assert review.decided_at is not None


def test_merge_moves_consent_to_surviving_profile(client):
    item = make_review_pair(client)
    new_golden_id = db.session.get(IdentityLink, ("pos", "R2")).golden_id
    db.session.add(Consent(golden_id=new_golden_id, purpose="analytics",
                           granted=True, source="web"))
    db.session.commit()

    assert decide(client, item["id"]).status_code == 200

    surviving_id = db.session.scalars(select(GoldenProfile)).one().golden_id
    consent = db.session.scalars(select(Consent)).one()
    assert consent.golden_id == surviving_id


def test_merge_rebuilds_golden_profile_fields(client):
    # R2 brings an email and a mobile that R1 did not have
    item = make_review_pair(client, {"email": "ravi@example.com",
                                     "email_verified": True, "mobile": "9876543210"})
    decide(client, item["id"])

    golden = db.session.scalars(select(GoldenProfile)).one()
    assert golden.email == "ravi@example.com"
    assert golden.mobile == "+919876543210"
    assert golden.name in ("RAVI KUMAR", "RAVI KUMARR")


def test_keep_separate_decision(client):
    item = make_review_pair(client)
    response = decide(client, item["id"], "keep_separate", "priya")
    assert response.status_code == 200
    assert response.get_json() == {"status": "kept_separate"}

    assert count(GoldenProfile) == 2          # nothing merged
    assert count(MergeAudit) == 0             # nothing to audit
    assert client.get("/api/v1/review-queue").get_json() == []


def test_unknown_review_id_returns_404(client):
    response = decide(client, "does-not-exist")
    assert response.status_code == 404
    assert "not found" in response.get_json()["error"]


def test_second_decision_returns_409(client):
    item = make_review_pair(client)
    assert decide(client, item["id"], "merge").status_code == 200

    second = decide(client, item["id"], "keep_separate")
    assert second.status_code == 409
    assert db.session.get(ReviewQueue, item["id"]).status == "merged"   # unchanged
    assert count(MergeAudit) == 1                                       # no second audit


def test_invalid_decision_returns_422_and_item_stays_open(client):
    item = make_review_pair(client)
    response = client.post(f"/api/v1/review-queue/{item['id']}/decision",
                           json={"decision": "maybe"})
    assert response.status_code == 422
    details = response.get_json()["details"]
    assert set(details) == {"decision", "reviewer"}
    assert len(client.get("/api/v1/review-queue").get_json()) == 1


def test_body_that_is_not_json_returns_400(client):
    item = make_review_pair(client)
    response = client.post(f"/api/v1/review-queue/{item['id']}/decision",
                           data="this is not json", content_type="text/plain")
    assert response.status_code == 400


# note: tests for the review tray: the table rules, the validator, GET and POST decision