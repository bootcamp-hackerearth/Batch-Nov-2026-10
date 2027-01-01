from tests.api_helpers import create_segment, add_consents_directly, ingest
from api.db_models import GoldenProfileModel

RULE = {"all": [{"field": "favourite_category", "op": "=", "value": "Unknown"}]}


def _people(client, count):
    ingest(client, "pos", [{"id": f"S{n}", "mobile": f"97{n:08d}", "name": f"Person {n}",
                            "postcode": str(600000 + n)} for n in range(count)])


def test_list_returns_saved_segments_with_member_counts(api_client):
    _people(api_client, 3)
    segment_id = create_segment(api_client, RULE, name="Everyone")
    body = api_client.get("/api/v1/segments").get_json()
    assert body["total"] == 1
    item = body["items"][0]
    assert item["segment_id"] == segment_id and item["name"] == "Everyone"
    assert item["member_count"] == 3
    assert set(item) == {"segment_id", "name", "owner", "member_count", "last_refreshed"}


def test_empty_list_when_no_segments_exist(api_client):
    body = api_client.get("/api/v1/segments").get_json()
    assert body == {"total": 0, "limit": 50, "offset": 0, "items": []}


def test_paging_with_limit_and_offset(api_client):
    _people(api_client, 2)
    create_segment(api_client, RULE, name="First")
    create_segment(api_client, RULE, name="Second")
    page = api_client.get("/api/v1/segments?limit=1&offset=1").get_json()
    assert page["total"] == 2 and len(page["items"]) == 1


def test_invalid_paging_returns_422(api_client):
    assert api_client.get("/api/v1/segments?limit=0").status_code == 422
    assert api_client.get("/api/v1/segments?offset=abc").status_code == 422