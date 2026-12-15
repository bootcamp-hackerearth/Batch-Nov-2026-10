import csv
from datetime import timedelta

import pytest

from api.clock import now_ist
from api.db_models import GoldenProfileModel, SegmentModel
from api.extensions import db
from api.services.refresh_service import refresh_due
from tests.api_helpers import add_consents_directly, create_segment, golden_id_of, ingest, member_ids

# With no sales every profile has favourite_category "Unknown", so this rule matches everyone.
EVERYONE = {"all": [{"field": "favourite_category", "op": "=", "value": "Unknown"}]}


def _person(number, **extra):
    return {"id": f"C{number}", "mobile": f"97{number:08d}", "name": f"Customer {number}",
            "postcode": str(500000 + number), **extra}


# ---------- T-07: export filter ----------

def test_t07_export_keeps_only_customers_with_channel_consent(api_client, tmp_path, monkeypatch):
    monkeypatch.setitem(api_client.application.config, "EXPORT_DIR", str(tmp_path))
    response = ingest(api_client, "pos", [_person(n) for n in range(100)])
    assert response.get_json()["loaded"] == 100

    all_ids = [row.golden_id for row in GoldenProfileModel.query.all()]
    assert len(all_ids) == 100
    add_consents_directly(all_ids[:70], "marketing_email", True)   # the other 30 have none

    segment_id = create_segment(api_client, EVERYONE)
    assert len(member_ids(segment_id)) == 100

    response = api_client.post(f"/api/v1/segments/{segment_id}/export",
                               json={"channel": "email"})
    db.session.commit()
    assert response.status_code == 202
    body = response.get_json()
    assert body["count"] == 70

    with open(tmp_path / f"{body['export_id']}.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    assert rows[0] == ["golden_id", "channel"]                     # R-06: only these columns
    assert len(rows) - 1 == 70
    assert {row[1] for row in rows[1:]} == {"email"}


def test_t07_export_returns_422_when_nobody_has_channel_consent(api_client, tmp_path, monkeypatch):
    monkeypatch.setitem(api_client.application.config, "EXPORT_DIR", str(tmp_path))
    ingest(api_client, "pos", [_person(n) for n in range(3)])
    add_consents_directly([row.golden_id for row in GoldenProfileModel.query.all()],
                          "marketing_email", True)
    segment_id = create_segment(api_client, EVERYONE)

    response = api_client.post(f"/api/v1/segments/{segment_id}/export", json={"channel": "sms"})
    assert response.status_code == 422


# ---------- T-08: under-18 exclusion ----------

def _years_ago(years):
    return (now_ist().date() - timedelta(days=years * 365)).isoformat()


def test_t08_under_18_is_not_in_the_segment(api_client):
    ingest(api_client, "pos", [_person(1, date_of_birth="1990-05-01"),       # adult
                               _person(2, date_of_birth=_years_ago(15)),     # under 18
                               _person(3)])                                  # age unknown
    segment_id = create_segment(api_client, EVERYONE)
    members = member_ids(segment_id)
    assert golden_id_of("pos", "C1") in members
    assert golden_id_of("pos", "C2") not in members                # R-07
    assert golden_id_of("pos", "C3") in members                    # unknown age is not excluded


def test_t08_nightly_refresh_keeps_under_18_out(api_client):
    ingest(api_client, "pos", [_person(1, date_of_birth="1990-05-01")])
    segment_id = create_segment(api_client, EVERYONE)
    ingest(api_client, "pos", [_person(2, date_of_birth=_years_ago(15))])   # arrives later
    db.session.get(SegmentModel, segment_id).last_refreshed = now_ist() - timedelta(days=2)
    db.session.commit()

    refresh_due(now_ist())
    members = member_ids(segment_id)
    assert golden_id_of("pos", "C1") in members
    assert golden_id_of("pos", "C2") not in members


# ---------- R-05: sensitive attributes cannot be used in rules ----------

@pytest.mark.parametrize("field", ["religion", "date_of_birth"])
def test_r05_rule_on_a_sensitive_attribute_returns_422(api_client, field):
    response = api_client.post("/api/v1/segments", json={
        "name": "Bad rule", "rule_json": {"all": [{"field": field, "op": "=", "value": "x"}]}})
    assert response.status_code == 422