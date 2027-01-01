from tests.api_helpers import create_segment, golden_id_of, ingest

RULE = {"all": [{"field": "favourite_category", "op": "=", "value": "Unknown"}]}


def test_stats_on_an_empty_database(api_client):
    body = api_client.get("/api/v1/stats").get_json()
    assert body["records"]["total"] == 0
    assert body["profiles"] == {"total": 0, "merged": 0}
    assert body["consent"]["marketing_email_granted"] == 0
    assert body["review"]["open"] == 0 and body["segments"]["total"] == 0


def test_stats_count_records_by_source_and_merged_profiles(api_client):
    ingest(api_client, "pos", [{"id": "P1", "mobile": "9810000001", "email": "uma@mail.com",
                                "name": "Uma Pillai", "postcode": "695001", "email_verified": True}])
    ingest(api_client, "ecom", [{"account_id": "E1", "phone": "9820000002", "email": "uma@mail.com",
                                 "name": "Uma P", "postcode": "695099", "email_verified": True}])
    body = api_client.get("/api/v1/stats").get_json()
    assert body["records"] == {"total": 2, "by_source": {"pos": 1, "ecom": 1, "loyalty": 0}}
    assert body["links"]["total"] == 2
    assert body["profiles"] == {"total": 1, "merged": 1}


def test_consent_count_uses_the_latest_change(api_client):
    ingest(api_client, "pos", [{"id": "P1", "mobile": "9810000001", "name": "Uma Pillai",
                                "postcode": "695001"}])
    golden_id = golden_id_of("pos", "P1")
    put = lambda granted: api_client.put(f"/api/v1/consent/{golden_id}", json={
        "purpose": "marketing_email", "granted": granted, "source": "web"})

    put(True)
    assert api_client.get("/api/v1/stats").get_json()["consent"]["marketing_email_granted"] == 1
    put(False)
    assert api_client.get("/api/v1/stats").get_json()["consent"]["marketing_email_granted"] == 0


def test_review_and_segment_counts(api_client):
    ingest(api_client, "pos", [{"id": "P1", "mobile": "9810000001", "name": "Priya Menon",
                                "postcode": "682020", "address_line": "5 Park Lane"}])
    ingest(api_client, "ecom", [{"account_id": "E1", "phone": "9820000002", "name": "Priya Menon",
                                 "postcode": "682020", "address_line": "5 Park Lane"}])
    create_segment(api_client, RULE, name="Everyone")
    body = api_client.get("/api/v1/stats").get_json()
    assert body["review"]["open"] == 1          # score 0.8 goes to the review queue
    assert body["segments"]["total"] == 1