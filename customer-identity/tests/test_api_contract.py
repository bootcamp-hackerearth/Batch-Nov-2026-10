import json

from app.extensions import db
from app.models import IdentityLink

PURPOSES = {"marketing_email", "marketing_sms", "marketing_whatsapp", "analytics"}


def post_lines(client, source, lines):
    body = "\n".join(l if isinstance(l, str) else json.dumps(l) for l in lines)
    return client.post(f"/api/v1/ingest/{source}", data=body, content_type="application/x-ndjson")


def load_two_look_alike_records(client):
    # P1 and P2: same postcode, nearly the same name, no shared email or mobile
    return post_lines(client, "pos", [
        {"source_id": "P1", "name": "Ravi Kumar", "postcode": "628001", "mobile": "9876543210"},
        {"source_id": "P2", "name": "Ravi Kumarr", "postcode": "628001"},
    ])


def test_all_seven_endpoints_respond_as_documented(client):
    # 1) POST /ingest/{source} -> 200 {loaded, rejected, reasons}
    response = load_two_look_alike_records(client)
    assert response.status_code == 200
    assert set(response.get_json()) == {"loaded", "rejected", "reasons"}
    assert response.get_json()["loaded"] == 2

    # 2) GET /review-queue -> 200 [ {pair, score, fields} ]
    response = client.get("/api/v1/review-queue")
    items = response.get_json()
    assert response.status_code == 200
    assert len(items) == 1
    assert {"pair", "score", "fields"} <= set(items[0])

    # 3) POST /review-queue/{id}/decision -> 200 {status}
    response = client.post(f"/api/v1/review-queue/{items[0]['id']}/decision",
                           json={"decision": "merge", "reviewer": "contract-test"})
    assert response.status_code == 200
    assert response.get_json() == {"status": "merged"}

    golden_id = db.session.get(IdentityLink, ("pos", "P1")).golden_id

    # 4) POST /golden/{golden_id}/unmerge -> 200 {new_golden_id}
    response = client.post(f"/api/v1/golden/{golden_id}/unmerge",
                           json={"source_system": "pos", "source_id": "P2", "reason": "contract test"})
    assert response.status_code == 200
    assert set(response.get_json()) == {"new_golden_id"}

    # 5) PUT /consent/{golden_id} -> 200 {consent}
    response = client.put(f"/api/v1/consent/{golden_id}",
                          json={"purpose": "marketing_email", "granted": True, "source": "web"})
    assert response.status_code == 200
    assert set(response.get_json()) == {"consent"}
    assert set(response.get_json()["consent"]) == PURPOSES

    # 6) POST /segments -> 201 {segment_id, member_count, samples[5]}
    response = client.post("/api/v1/segments", json={
        "name": "Contract test",
        "rule_json": {"all": [{"field": "consent.marketing_email", "op": "=", "value": True}]},
    })
    body = response.get_json()
    assert response.status_code == 201
    assert set(body) == {"segment_id", "member_count", "samples"}
    assert body["member_count"] == 1
    assert len(body["samples"]) <= 5

    # 7) POST /segments/{id}/export -> 202 {export_id, count}
    response = client.post(f"/api/v1/segments/{body['segment_id']}/export", json={"channel": "email"})
    assert response.status_code == 202
    assert set(response.get_json()) == {"export_id", "count"}
    assert response.get_json()["count"] == 1


def test_documented_error_codes(client):
    load_two_look_alike_records(client)
    review_id = client.get("/api/v1/review-queue").get_json()[0]["id"]
    p1_profile = db.session.get(IdentityLink, ("pos", "P1")).golden_id

    # ingest: 400 if the source is unknown
    assert post_lines(client, "whatsapp", [{"source_id": "1"}]).status_code == 400

    # decision: 404 unknown item, 422 bad body, 200 then 409 "already decided"
    decide = f"/api/v1/review-queue/{review_id}/decision"
    assert client.post("/api/v1/review-queue/no-such-item/decision",
                       json={"decision": "merge", "reviewer": "x"}).status_code == 404
    assert client.post(decide, json={"decision": "maybe"}).status_code == 422
    assert client.post(decide, json={"decision": "keep_separate", "reviewer": "x"}).status_code == 200
    assert client.post(decide, json={"decision": "merge", "reviewer": "x"}).status_code == 409

    # unmerge: 404 unknown profile, 422 if it is the only link (P1 is alone after "keep_separate")
    body = {"source_system": "pos", "source_id": "P1", "reason": "test"}
    assert client.post("/api/v1/golden/no-such-profile/unmerge", json=body).status_code == 404
    assert client.post(f"/api/v1/golden/{p1_profile}/unmerge", json=body).status_code == 422

    # consent: 404 unknown profile, 422 unknown purpose
    good = {"purpose": "analytics", "granted": True, "source": "web"}
    assert client.put("/api/v1/consent/no-such-profile", json=good).status_code == 404
    assert client.put(f"/api/v1/consent/{p1_profile}",
                      json=dict(good, purpose="telepathy")).status_code == 422

    # segments: 422 invalid rule
    assert client.post("/api/v1/segments", json={
        "name": "bad", "rule_json": {"all": [{"field": "shoe_size", "op": "=", "value": 1}]},
    }).status_code == 422

    # export: 422 if the channel consent filter removes everyone
    segment_id = client.post("/api/v1/segments", json={
        "name": "everyone", "rule_json": {"all": [{"field": "total_spend_12m", "op": ">=", "value": 0}]},
    }).get_json()["segment_id"]
    assert client.post(f"/api/v1/segments/{segment_id}/export",
                       json={"channel": "email"}).status_code == 422


# Test 1 walks through all 7 endpoints in the order a real user would
# Test 2 checks the documented error codes of every endpoint