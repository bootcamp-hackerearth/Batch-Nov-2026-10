import pytest

from tests.api_helpers import ingest


def _three_records(client):
    """P1 and E1 share a verified email (one profile with 2 records); P2 is separate."""
    ingest(client, "pos", [{"id": "P1", "mobile": "9810000001", "email": "uma@mail.com",
                            "name": "Uma Pillai", "postcode": "695001", "email_verified": True}])
    ingest(client, "ecom", [{"account_id": "E1", "phone": "9820000002", "email": "uma@mail.com",
                             "name": "Uma P", "postcode": "695099", "email_verified": True}])
    ingest(client, "pos", [{"id": "P2", "mobile": "9810000002", "name": "Ravi Menon",
                            "postcode": "695002"}])


def _list(client, query=""):
    response = client.get(f"/api/v1/golden{query}")
    return response.status_code, response.get_json()


def test_list_returns_profiles_with_their_records(api_client):
    _three_records(api_client)
    status, body = _list(api_client)
    assert status == 200
    assert body["total"] == 2 and len(body["items"]) == 2

    merged = next(item for item in body["items"] if item["record_count"] == 2)
    assert sorted(record["source_id"] for record in merged["records"]) == ["E1", "P1"]
    assert {record["source_system"] for record in merged["records"]} == {"pos", "ecom"}
    assert merged["name"] and merged["visits_12m"] == 0 and merged["total_spend_12m"] == 0.0
    assert set(merged) == {"golden_id", "name", "first_seen", "last_seen", "total_spend_12m",
                           "visits_12m", "favourite_category", "record_count", "records"}
    assert "mobile" not in merged and "email" not in merged       # contact details are not listed


def test_min_records_2_returns_only_merged_profiles(api_client):
    _three_records(api_client)
    status, body = _list(api_client, "?min_records=2")
    assert status == 200
    assert body["total"] == 1
    assert body["items"][0]["record_count"] == 2


def test_paging_with_limit_and_offset(api_client):
    _three_records(api_client)
    _, first = _list(api_client, "?limit=1&offset=0")
    _, second = _list(api_client, "?limit=1&offset=1")
    assert first["total"] == second["total"] == 2
    assert len(first["items"]) == len(second["items"]) == 1
    assert (second["limit"], second["offset"]) == (1, 1)
    assert first["items"][0]["golden_id"] != second["items"][0]["golden_id"]


@pytest.mark.parametrize("query", ["?limit=0", "?limit=201", "?limit=abc",
                                   "?offset=-1", "?min_records=0"])
def test_invalid_paging_values_return_422(api_client, query):
    status, body = _list(api_client, query)
    assert status == 422
    assert "error" in body


def test_empty_database_returns_an_empty_list(api_client):
    status, body = _list(api_client)
    assert status == 200
    assert body == {"total": 0, "limit": 50, "offset": 0, "items": []}


def test_list_changes_after_an_unmerge(api_client):
    _three_records(api_client)
    _, body = _list(api_client, "?min_records=2")
    golden_id = body["items"][0]["golden_id"]

    response = api_client.post(f"/api/v1/golden/{golden_id}/unmerge",
                               json={"source_system": "ecom", "source_id": "E1"})
    assert response.status_code == 200

    assert _list(api_client, "?min_records=2")[1]["total"] == 0
    assert _list(api_client)[1]["total"] == 3