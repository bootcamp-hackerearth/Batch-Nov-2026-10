"""The status-code contract from TDD section 14, one row per error."""
import pytest

from app import create_app
from app.config import DevelopmentConfig
from tests.conftest import API, profile_id


def test_health(client):
    assert client.get(f"{API}/health").get_json() == {
        "status": "ok",
        "database": "sqlite",
    }


def test_app_requires_database_url(monkeypatch):
    monkeypatch.setattr(DevelopmentConfig, "SQLALCHEMY_DATABASE_URI", None)
    with pytest.raises(RuntimeError, match="DATABASE_URL is not set"):
        create_app("development")


def test_unknown_source_is_400(client):
    r = client.post(f"{API}/ingest/fax", json={"records": []})
    assert r.status_code == 400 and "error" in r.get_json()


@pytest.mark.parametrize("body", [None, {"records": "nope"}, {}])
def test_bad_ingest_body_is_400(client, body):
    assert client.post(f"{API}/ingest/pos", json=body).status_code == 400


def test_bad_rows_are_skipped_not_fatal(client):
    r = client.post(f"{API}/ingest/pos", json={"records": [{"name": "No id"},
                                                           {"id": "A", "name": "Ok"}]})
    body = r.get_json()
    assert r.status_code == 201 and body["loaded"] == 1 and body["skipped"] == 1


def test_review_queue_empty_is_200(client):
    assert client.get(f"{API}/review-queue").get_json() == {"count": 0, "items": []}


def test_review_decision_404_and_409(seeded):
    assert seeded.post(f"{API}/review-queue/999/decision", json={"decision": "accept"}).status_code == 404
    item_id = seeded.get(f"{API}/review-queue").get_json()["items"][0]["id"]
    assert seeded.post(f"{API}/review-queue/{item_id}/decision", json={"decision": "reject"}).status_code == 200
    assert seeded.post(f"{API}/review-queue/{item_id}/decision", json={"decision": "accept"}).status_code == 409
    assert seeded.post(f"{API}/review-queue/{item_id}/decision", json={"decision": "maybe"}).status_code == 422


def test_unmerge_404(seeded):
    assert seeded.post(f"{API}/golden/G-9999/unmerge",
                       json={"source_system": "pos", "source_id": "P1"}).status_code == 404
    gid = profile_id(seeded, "priya sharma")
    assert seeded.post(f"{API}/golden/{gid}/unmerge",
                       json={"source_system": "pos", "source_id": "NOPE"}).status_code == 404
    assert seeded.post(f"{API}/golden/{gid}/unmerge", json={}).status_code == 422


@pytest.mark.parametrize("body", [{}, {"bogus": True}, {"marketing_email": "yes"}])
def test_consent_422(seeded, body):
    gid = profile_id(seeded, "priya sharma")
    assert seeded.put(f"{API}/consent/{gid}", json=body).status_code == 422


def test_consent_404_unknown_profile(client):
    assert client.put(f"{API}/consent/G-9999", json={"marketing_email": True}).status_code == 404


@pytest.mark.parametrize("payload", [
    {"name": "x"},
    {"name": "x", "rules": []},
    {"name": "x", "rules": [{"field": "colour", "op": "=", "value": "red"}]},
    {"name": "x", "rules": [{"field": "visits_12m", "op": "~", "value": 3}]},
    {"rules": [{"field": "visits_12m", "op": ">", "value": 3}]},
])
def test_segment_invalid_rule_422(client, payload):
    assert client.post(f"{API}/segments", json=payload).status_code == 422


def test_duplicate_segment_name_409(client):
    rules = [{"field": "visits_12m", "op": ">", "value": 3}]
    assert client.post(f"{API}/segments", json={"name": "A", "rules": rules}).status_code == 201
    assert client.post(f"{API}/segments", json={"name": "A", "rules": rules}).status_code == 409


def test_export_404_and_bad_channel_422(seeded):
    assert seeded.post(f"{API}/segments/99/export", json={"channel": "email"}).status_code == 404
    sid = seeded.post(f"{API}/segments", json={"name": "S", "rules": [
        {"field": "visits_12m", "op": ">", "value": 1}]}).get_json()["segment_id"]
    assert seeded.post(f"{API}/segments/{sid}/export", json={"channel": "fax"}).status_code == 422
    assert seeded.post(f"{API}/segments/{sid}/export", json={"channel": "email"}).status_code == 422


def test_unknown_url_is_json_404(client):
    r = client.get(f"{API}/nothing-here")
    assert r.status_code == 404 and "error" in r.get_json()
