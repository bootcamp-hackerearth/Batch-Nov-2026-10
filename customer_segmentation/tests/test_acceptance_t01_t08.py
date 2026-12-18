"""Sprint 2 acceptance tests T-01 to T-08, run against the real API and database."""
import pytest

from app.extensions import db
from app.models import GoldenProfile, IdentityLink, SourceRecord
from ingest.normalise import normalise_mobile
from tests.conftest import API, SAMPLE, profile_id


# ---- T-01 Mobile normalisation ---------------------------------------------------------
@pytest.mark.parametrize("raw,expected", [
    ("98765 43210", "+919876543210"), ("+91 98765-43210", "+919876543210"),
    ("09876543210", "+919876543210"), ("123", None)])
def test_t01_mobile_normalisation_function(raw, expected):
    assert normalise_mobile(raw) == expected


def test_t01_ingest_stores_e164(client):
    r = client.post(f"{API}/ingest/pos", json={"records": [
        {"id": "P1", "name": "Priya Sharma", "mobile": "98765 43210"}]})
    assert r.status_code == 201
    assert db.session.get(SourceRecord, ("pos", "P1")).mobile_norm == "+919876543210"


# ---- T-02 Deterministic link -------------------------------------------------------------
def test_t02_same_mobile_links_to_one_golden_profile(client):
    client.post(f"{API}/ingest/pos", json={"records": [
        {"id": "P1", "name": "Priya Sharma", "mobile": "98765 43210"}]})
    r = client.post(f"{API}/ingest/ecommerce", json={"records": [
        {"account_id": "E1", "name": "Someone Else", "phone": "+919876543210"}]})
    assert r.status_code == 201
    assert db.session.query(GoldenProfile).count() == 1
    links = db.session.query(IdentityLink).all()
    assert len({l.golden_id for l in links}) == 1
    assert "mobile" in {l.match_rule for l in links}


def test_t02_sample_data_merges_priya_three_ways(seeded):
    detail = seeded.get(f"{API}/golden/{profile_id(seeded, 'priya sharma')}").get_json()
    assert len(detail["sources"]) == 3
    assert detail["total_spend_12m"] == 12200 and detail["visits_12m"] == 13


# ---- T-03 Name alone does not match ----------------------------------------------------------
def test_t03_same_name_different_postcode_stays_separate(client):
    client.post(f"{API}/ingest/pos", json={"records": [
        {"id": "A", "name": "Priya Sharma", "postcode": "111111"}]})
    client.post(f"{API}/ingest/ecommerce", json={"records": [
        {"account_id": "B", "name": "Priya Sharma", "postcode": "222222"}]})
    assert db.session.query(GoldenProfile).count() == 2
    assert client.get(f"{API}/review-queue").get_json()["count"] == 0


# ---- T-04 Probabilistic thresholds ------------------------------------------------------------
def test_t04_score_080_goes_to_review_queue(seeded):
    queue = seeded.get(f"{API}/review-queue").get_json()
    assert queue["count"] == 1
    assert queue["items"][0]["score"] == 0.8
    assert db.session.query(GoldenProfile).count() == 4          # not merged yet


def test_t04_score_at_or_above_090_merges_automatically(client):
    client.post(f"{API}/ingest/pos", json={"records": [
        {"id": "X1", "name": "Sam Lee", "email": "sam@a.com", "postcode": "10001"}]})
    client.post(f"{API}/ingest/ecommerce", json={"records": [
        {"account_id": "X2", "name": "Sam Lee", "email": "sam@b.com", "postcode": "10001"}]})
    assert db.session.query(GoldenProfile).count() == 1
    assert client.get(f"{API}/review-queue").get_json()["count"] == 0


def test_t04_accepting_a_review_merges_the_profiles(seeded):
    item = seeded.get(f"{API}/review-queue").get_json()["items"][0]
    r = seeded.post(f"{API}/review-queue/{item['id']}/decision", json={"decision": "accept"})
    assert r.status_code == 200 and r.get_json()["status"] == "accepted"
    assert db.session.query(GoldenProfile).count() == 3


# ---- T-05 Unmerge --------------------------------------------------------------------------------
def test_t05_unmerge_splits_one_source_record(seeded):
    gid = profile_id(seeded, "priya sharma")
    r = seeded.post(f"{API}/golden/{gid}/unmerge",
                    json={"source_system": "ecommerce", "source_id": "E1"})
    assert r.status_code == 200
    assert r.get_json()["new_golden_id"] != gid
    assert db.session.query(GoldenProfile).count() == 5
    assert len(seeded.get(f"{API}/golden/{gid}").get_json()["sources"]) == 2


def test_t05_unmerge_is_not_undone_by_the_next_matching_run(seeded):
    gid = profile_id(seeded, "priya sharma")
    seeded.post(f"{API}/golden/{gid}/unmerge", json={"source_system": "ecommerce", "source_id": "E1"})
    seeded.post(f"{API}/ingest/ecommerce", json={"records": SAMPLE["ecommerce"]})
    assert db.session.query(GoldenProfile).count() == 5


def test_t05_unmerge_only_link_is_422(seeded):
    gid = profile_id(seeded, "anita rao")
    r = seeded.post(f"{API}/golden/{gid}/unmerge", json={"source_system": "pos", "source_id": "P3"})
    assert r.status_code == 422


# ---- T-06 Consent removal ---------------------------------------------------------------------------
def _apparel_email_segment(client):
    r = client.post(f"{API}/segments", json={"name": "Apparel Email Fans", "rules": [
        {"field": "favourite_category", "op": "=", "value": "Apparel"},
        {"field": "consent.marketing_email", "op": "=", "value": True}]})
    assert r.status_code == 201
    return r.get_json()["segment_id"]


def test_t06_withdrawn_consent_removes_member(seeded):
    gid = profile_id(seeded, "priya sharma")
    seeded.put(f"{API}/consent/{gid}", json={"marketing_email": True})
    sid = _apparel_email_segment(seeded)
    assert seeded.post(f"{API}/segments/{sid}/refresh").get_json()["member_count"] == 1
    seeded.put(f"{API}/consent/{gid}", json={"marketing_email": False})
    assert seeded.post(f"{API}/segments/{sid}/refresh").get_json()["member_count"] == 0
    assert seeded.post(f"{API}/segments/{sid}/export", json={"channel": "email"}).status_code == 422


# ---- T-07 Export filter -------------------------------------------------------------------------------
def test_t07_export_has_only_consenting_members_and_two_fields(seeded):
    gid = profile_id(seeded, "priya sharma")
    seeded.put(f"{API}/consent/{gid}", json={"marketing_email": True, "marketing_sms": False})
    sid = _apparel_email_segment(seeded)
    r = seeded.post(f"{API}/segments/{sid}/export", json={"channel": "email"})
    assert r.status_code == 200
    body = r.get_json()
    assert body["count"] == 1
    assert body["members"] == [{"golden_id": gid, "channel": "email"}]    # no name, phone or email
    assert seeded.post(f"{API}/segments/{sid}/export", json={"channel": "sms"}).status_code == 422


# ---- T-08 Under-18 exclusion -----------------------------------------------------------------------------
def test_t08_under_18_never_in_segment_or_export(seeded):
    for p in seeded.get(f"{API}/golden").get_json()["items"]:
        seeded.put(f"{API}/consent/{p['golden_id']}", json={"marketing_email": True})
    r = seeded.post(f"{API}/segments", json={"name": "Big spenders", "rules": [
        {"field": "total_spend_12m", "op": ">=", "value": 10000}]})
    sid = r.get_json()["segment_id"]
    anita = profile_id(seeded, "anita rao")
    export = seeded.post(f"{API}/segments/{sid}/export", json={"channel": "email"}).get_json()
    ids = [m["golden_id"] for m in export["members"]]
    assert anita not in ids
    assert sorted(ids) == sorted([profile_id(seeded, "priya sharma")] +
                                 [p["golden_id"] for p in seeded.get(f"{API}/golden").get_json()["items"]
                                  if p["name"] == "rahul kumar" and p["total_spend_12m"] >= 10000])
