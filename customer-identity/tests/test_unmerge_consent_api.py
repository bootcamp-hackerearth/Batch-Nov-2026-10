import json
import sqlite3

import pytest
from sqlalchemy import event, func, select
from sqlalchemy.engine import Engine

from app import create_app
from app.extensions import db
from app.models import GoldenProfile, IdentityLink, MergeAudit, Consent
from app.utils.validators import validate_unmerge_data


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


def make_three_link_golden(client):
    # A (pos), B (ecom) and C (loyalty) all end up in ONE golden profile
    # B joins A by the same verified email, C joins A by the same mobile
    
    post_lines(client, "pos", [{"source_id": "A", "name": "Ravi Kumar", "email": "r@x.com",
                                "email_verified": True, "mobile": "9876543210"}])
    post_lines(client, "ecom", [{"account_id": "B", "name": "Rajesh Other", "email": "r@x.com",
                                 "email_verified": True, "phone": "9123456780"}])
    post_lines(client, "loyalty", [{"member_id": "C", "name": "Ravi Kumar",
                                    "mobile": "9876543210"}])
    return db.session.get(IdentityLink, ("pos", "A")).golden_id


def make_single_golden(client):
    post_lines(client, "pos", [{"source_id": "A", "name": "Ravi Kumar"}])
    return db.session.get(IdentityLink, ("pos", "A")).golden_id


def unmerge(client, golden_id, source_system="ecom", source_id="B",
            reason="different person", **extra):
    body = {"source_system": source_system, "source_id": source_id, "reason": reason}
    body.update(extra)
    return client.post(f"/api/v1/golden/{golden_id}/unmerge", json=body)


def put_consent(client, golden_id, purpose="marketing_email", granted=True, source="web"):
    return client.put(f"/api/v1/consent/{golden_id}",
                      json={"purpose": purpose, "granted": granted, "source": source})


# ---------- unmerge ----------
# test case T-05

def test_unmerge_splits_one_record_out(client):          
    golden_id = make_three_link_golden(client)
    assert count(GoldenProfile) == 1
    assert count(IdentityLink) == 3

    response = unmerge(client, golden_id)
    assert response.status_code == 200
    new_id = response.get_json()["new_golden_id"]
    assert new_id != golden_id
    assert count(GoldenProfile) == 2

    # B now stands alone; A and C stay together
    link_b = db.session.get(IdentityLink, ("ecom", "B"))
    assert link_b.golden_id == new_id
    assert link_b.match_rule == "manual"
    assert float(link_b.score) == 1.0
    assert db.session.get(IdentityLink, ("pos", "A")).golden_id == golden_id
    assert db.session.get(IdentityLink, ("loyalty", "C")).golden_id == golden_id

    # both profiles were recalculated from the records they now have
    old = db.session.get(GoldenProfile, golden_id)
    new = db.session.get(GoldenProfile, new_id)
    assert old.name == "RAVI KUMAR"
    assert old.mobile == "+919876543210"
    assert new.name == "RAJESH OTHER"
    assert new.mobile == "+919123456780"
    assert new.email == "r@x.com"

    # the audit row
    audit = db.session.scalars(select(MergeAudit).where(MergeAudit.action == "unmerge")).one()
    assert audit.golden_id == golden_id
    assert audit.performed_by == "system"
    assert audit.source_refs[0]["source_id"] == "B"
    assert audit.source_refs[0]["reason"] == "different person"
    assert audit.source_refs[0]["new_golden_id"] == new_id


def test_unmerge_unknown_profile_returns_404(client):
    response = unmerge(client, "no-such-profile")
    assert response.status_code == 404
    assert "not found" in response.get_json()["error"]


def test_unmerge_record_from_another_profile_returns_404(client):
    golden_id = make_three_link_golden(client)
    # D is a different customer with a profile of its own
    post_lines(client, "pos", [{"source_id": "D", "name": "Someone Else", "mobile": "9000000001"}])

    response = unmerge(client, golden_id, "pos", "D")
    assert response.status_code == 404
    assert count(GoldenProfile) == 2          # nothing changed


def test_unmerge_only_link_returns_422(client):
    golden_id = make_single_golden(client)

    response = unmerge(client, golden_id, "pos", "A")
    assert response.status_code == 422
    assert "only" in response.get_json()["error"]
    assert count(GoldenProfile) == 1
    assert count(MergeAudit) == 0


def test_unmerge_bad_fields_return_422(client):
    golden_id = make_three_link_golden(client)
    response = client.post(f"/api/v1/golden/{golden_id}/unmerge", json={})
    assert response.status_code == 422
    assert set(response.get_json()["details"]) == {"source_system", "source_id", "reason"}


def test_unmerge_body_not_json_returns_400(client):
    golden_id = make_three_link_golden(client)
    response = client.post(f"/api/v1/golden/{golden_id}/unmerge",
                           data="not json", content_type="text/plain")
    assert response.status_code == 400


def test_unmerged_record_stays_separate_after_reload(client):
    golden_id = make_three_link_golden(client)
    new_id = unmerge(client, golden_id).get_json()["new_golden_id"]

    # load B again: it must NOT jump back into the old profile
    post_lines(client, "ecom", [{"account_id": "B", "name": "Rajesh Other", "email": "r@x.com",
                                 "email_verified": True, "phone": "9123456780"}])
    assert count(GoldenProfile) == 2
    assert count(IdentityLink) == 3
    assert db.session.get(IdentityLink, ("ecom", "B")).golden_id == new_id


def test_unmerge_does_not_copy_consent(client):
    golden_id = make_three_link_golden(client)
    put_consent(client, golden_id, "analytics", True, "web")

    new_id = unmerge(client, golden_id).get_json()["new_golden_id"]

    old_rows = db.session.scalar(
        select(func.count()).select_from(Consent).where(Consent.golden_id == golden_id))
    new_rows = db.session.scalar(
        select(func.count()).select_from(Consent).where(Consent.golden_id == new_id))
    assert old_rows == 1
    assert new_rows == 0                      # new profile starts with no consent


# ---------- consent ----------

def test_put_consent_grants(client):
    golden_id = make_single_golden(client)
    response = put_consent(client, golden_id, "marketing_email", True, "web")
    assert response.status_code == 200
    assert response.get_json()["consent"] == {
        "marketing_email": True,
        "marketing_sms": None,          # never recorded
        "marketing_whatsapp": None,
        "analytics": None,
    }


def test_withdrawal_keeps_history_and_latest_wins(client):
    golden_id = make_single_golden(client)
    put_consent(client, golden_id, "marketing_email", True, "web")
    response = put_consent(client, golden_id, "marketing_email", False, "call_centre")

    assert response.get_json()["consent"]["marketing_email"] is False
    assert count(Consent) == 2                # nothing was overwritten


def test_purposes_are_independent(client):
    golden_id = make_single_golden(client)
    put_consent(client, golden_id, "marketing_email", True, "web")
    response = put_consent(client, golden_id, "marketing_sms", False, "store")

    consent = response.get_json()["consent"]
    assert consent["marketing_email"] is True
    assert consent["marketing_sms"] is False


def test_consent_unknown_profile_returns_404(client):
    response = put_consent(client, "no-such-profile")
    assert response.status_code == 404


def test_consent_unknown_purpose_returns_422(client):
    golden_id = make_single_golden(client)
    response = put_consent(client, golden_id, purpose="telepathy")
    assert response.status_code == 422
    assert "purpose" in response.get_json()["details"]
    assert count(Consent) == 0                # nothing was saved


def test_consent_bad_granted_and_missing_source_return_422(client):
    golden_id = make_single_golden(client)
    response = client.put(f"/api/v1/consent/{golden_id}",
                          json={"purpose": "analytics", "granted": "yes"})
    assert response.status_code == 422
    assert set(response.get_json()["details"]) == {"granted", "source"}


def test_consent_body_not_json_returns_400(client):
    golden_id = make_single_golden(client)
    response = client.put(f"/api/v1/consent/{golden_id}",
                          data="not json", content_type="text/plain")
    assert response.status_code == 400


def test_consent_source_and_time_are_stored(client):
    golden_id = make_single_golden(client)
    put_consent(client, golden_id, "marketing_whatsapp", True, "call_centre")

    row = db.session.scalars(select(Consent)).one()
    assert row.source == "call_centre"
    assert row.changed_at is not None
    assert row.granted is True


# ---------- validator ----------

def test_valid_unmerge_has_no_errors():
    data = {"source_system": "ecom", "source_id": "B", "reason": "different person"}
    assert validate_unmerge_data(data) == {}


def test_unmerge_missing_fields_reported():
    errors = validate_unmerge_data({"source_system": "whatsapp", "performed_by": ""})
    assert set(errors) == {"source_system", "source_id", "reason", "performed_by"}