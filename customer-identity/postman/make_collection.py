import json
from pathlib import Path

JSON_HEADER = {"key": "Content-Type", "value": "application/json"}
NDJSON_HEADER = {"key": "Content-Type", "value": "application/x-ndjson"}


def status_test(code):
    return f'pm.test("status is {code}", function () {{ pm.response.to.have.status({code}); }});'


def make_request(name, method, path, body=None, ndjson=None, checks=()):
    # body   = a Python dict, sent as JSON
    # ndjson = a list of text lines, sent as NDJSON (used by the ingest endpoint)
    request = {
        "method": method,
        "header": [],
        "url": {
            "raw": "{{baseUrl}}/" + path,
            "host": ["{{baseUrl}}"],
            "path": path.split("/"),
        },
    }
    if body is not None:
        request["header"].append(JSON_HEADER)
        request["body"] = {
            "mode": "raw",
            "raw": json.dumps(body, indent=2),
            "options": {"raw": {"language": "json"}},
        }
    if ndjson is not None:
        request["header"].append(NDJSON_HEADER)
        request["body"] = {
            "mode": "raw",
            "raw": "\n".join(ndjson),
            "options": {"raw": {"language": "text"}},
        }
    script = {"listen": "test", "script": {"type": "text/javascript", "exec": list(checks)}}
    return {"name": name, "event": [script], "request": request}


def folder(name, items):
    return {"name": name, "item": items}


# ---------- 0) health ----------
health = folder("0 - Health", [
    make_request("Health check", "GET", "health", checks=[
        status_test(200),
        'pm.test("service is ok", function () { pm.expect(pm.response.json().status).to.eql("ok"); });',
    ]),
])

# ---------- 1) POST /ingest/{source} ----------
ingest = folder("1 - Ingest  (POST /ingest/{source})", [
    make_request("Load POS records (2 good lines)", "POST", "ingest/pos", ndjson=[
        json.dumps({"source_id": "PM1", "name": "Meera Nair", "postcode": "695001",
                    "mobile": "098765 43210"}),
        json.dumps({"source_id": "PM2", "name": "Meera Nairr", "postcode": "695001"}),
    ], checks=[
        status_test(200),
        'pm.test("2 loaded, 0 rejected", function () { const j = pm.response.json(); pm.expect(j.loaded).to.eql(2); pm.expect(j.rejected).to.eql(0); });',
    ]),
    make_request("Bad lines are rejected with reasons", "POST", "ingest/pos", ndjson=[
        "this is not json",
        json.dumps({"source_id": "PM3", "mobile": "12345"}),
    ], checks=[
        status_test(200),
        'pm.test("2 rejected, each with a reason", function () { const j = pm.response.json(); pm.expect(j.loaded).to.eql(0); pm.expect(j.rejected).to.eql(2); pm.expect(j.reasons.length).to.eql(2); });',
    ]),
    make_request("Unknown source (400)", "POST", "ingest/whatsapp",
                 ndjson=[json.dumps({"source_id": "1"})], checks=[status_test(400)]),
])

# ---------- 2) review queue ----------
review = folder("2 - Review queue  (GET /review-queue, POST .../decision)", [
    make_request("List the review queue", "GET", "review-queue", checks=[
        status_test(200),
        'const items = pm.response.json();',
        'const item = items.find(function (i) { return i.pair.new.source_id === "PM2"; });',
        'pm.test("PM2 is waiting in the queue", function () { pm.expect(item).to.not.be.undefined; });',
        'pm.test("item has id, pair, score, fields, created_at", function () { pm.expect(item).to.have.all.keys("id", "pair", "score", "fields", "created_at"); });',
        'if (item) { pm.collectionVariables.set("reviewId", item.id); }',
    ]),
    make_request("Decision with a bad body (422)", "POST", "review-queue/{{reviewId}}/decision",
                 body={"decision": "maybe"}, checks=[
        status_test(422),
        'pm.test("field errors are listed", function () { const d = pm.response.json().details; pm.expect(d).to.have.property("decision"); pm.expect(d).to.have.property("reviewer"); });',
    ]),
    make_request("Decision on an unknown item (404)", "POST", "review-queue/does-not-exist/decision",
                 body={"decision": "merge", "reviewer": "viva"}, checks=[status_test(404)]),
    make_request("Decision: merge (200)", "POST", "review-queue/{{reviewId}}/decision",
                 body={"decision": "merge", "reviewer": "viva"}, checks=[
        status_test(200),
        'pm.test("status is merged", function () { pm.expect(pm.response.json().status).to.eql("merged"); });',
    ]),
    make_request("Decide the same item again (409)", "POST", "review-queue/{{reviewId}}/decision",
                 body={"decision": "keep_separate", "reviewer": "viva"}, checks=[status_test(409)]),
])

# ---------- 3) unmerge ----------
golden = folder("3 - Unmerge  (POST /golden/{id}/unmerge)   needs goldenId, see README", [
    make_request("Unmerge PM2 from the profile (200)", "POST", "golden/{{goldenId}}/unmerge",
                 body={"source_system": "pos", "source_id": "PM2", "reason": "collection demo"}, checks=[
        status_test(200),
        'pm.test("a new golden id is returned", function () { pm.expect(pm.response.json().new_golden_id).to.be.a("string"); });',
        'pm.collectionVariables.set("newGoldenId", pm.response.json().new_golden_id);',
    ]),
    make_request("Unmerge the only link (422)", "POST", "golden/{{newGoldenId}}/unmerge",
                 body={"source_system": "pos", "source_id": "PM2", "reason": "collection demo"}, checks=[
        status_test(422),
        'pm.test("message says it is the only record", function () { pm.expect(pm.response.json().error).to.include("only"); });',
    ]),
    make_request("Unknown profile (404)", "POST", "golden/does-not-exist/unmerge",
                 body={"source_system": "pos", "source_id": "PM2", "reason": "x"}, checks=[status_test(404)]),
    make_request("Missing fields (422)", "POST", "golden/{{goldenId}}/unmerge", body={}, checks=[
        status_test(422),
        'pm.test("three field errors", function () { pm.expect(Object.keys(pm.response.json().details).length).to.eql(3); });',
    ]),
])

# ---------- 4) consent ----------
consent = folder("4 - Consent  (PUT /consent/{id})", [
    make_request("Grant marketing_email (200)", "PUT", "consent/{{goldenId}}",
                 body={"purpose": "marketing_email", "granted": True, "source": "web"}, checks=[
        status_test(200),
        'pm.test("email is true and all 4 purposes are listed", function () { const c = pm.response.json().consent; pm.expect(c.marketing_email).to.eql(true); pm.expect(Object.keys(c).length).to.eql(4); });',
    ]),
    make_request("Unknown purpose (422)", "PUT", "consent/{{goldenId}}",
                 body={"purpose": "telepathy", "granted": True, "source": "web"}, checks=[
        status_test(422),
        'pm.test("purpose error is listed", function () { pm.expect(pm.response.json().details).to.have.property("purpose"); });',
    ]),
    make_request("Unknown profile (404)", "PUT", "consent/does-not-exist",
                 body={"purpose": "analytics", "granted": True, "source": "web"}, checks=[status_test(404)]),
])

# ---------- 5) segments ----------
segments = folder("5 - Segments  (POST /segments)", [
    make_request("Create a segment (201)", "POST", "segments", body={
        "name": "Collection demo - email consenters",
        "rule_json": {"all": [{"field": "consent.marketing_email", "op": "=", "value": True}]},
    }, checks=[
        status_test(201),
        'const j = pm.response.json();',
        'pm.test("has a segment id, a count and at most 5 samples", function () { pm.expect(j.segment_id).to.be.a("string"); pm.expect(j.member_count).to.be.at.least(1); pm.expect(j.samples.length).to.be.at.most(5); });',
        'pm.collectionVariables.set("segmentId", j.segment_id);',
    ]),
    make_request("Sensitive attribute is refused (422)", "POST", "segments", body={
        "name": "Targeting by religion",
        "rule_json": {"all": [{"field": "religion", "op": "=", "value": "x"}]},
    }, checks=[
        status_test(422),
        'pm.test("message says sensitive", function () { pm.expect(pm.response.json().details["all[0].field"]).to.include("sensitive"); });',
    ]),
    make_request("Missing name and rule (422)", "POST", "segments", body={}, checks=[
        status_test(422),
        'pm.test("name and rule_json are reported", function () { const d = pm.response.json().details; pm.expect(d).to.have.property("name"); pm.expect(d).to.have.property("rule_json"); });',
    ]),
])

# ---------- 6) export ----------
export = folder("6 - Export  (POST /segments/{id}/export)", [
    make_request("Export on email (202)", "POST", "segments/{{segmentId}}/export",
                 body={"channel": "email"}, checks=[
        status_test(202),
        'const j = pm.response.json();',
        'pm.test("has an export id and a count", function () { pm.expect(j.export_id.length).to.eql(36); pm.expect(j.count).to.be.at.least(1); });',
        'pm.collectionVariables.set("exportCount", j.count);',
    ]),
    make_request("Export on whatsapp: nobody agreed (422)", "POST", "segments/{{segmentId}}/export",
                 body={"channel": "whatsapp"}, checks=[status_test(422)]),
    make_request("Invalid channel (422)", "POST", "segments/{{segmentId}}/export",
                 body={"channel": "fax"}, checks=[
        status_test(422),
        'pm.test("channel error is listed", function () { pm.expect(pm.response.json().details).to.have.property("channel"); });',
    ]),
    make_request("Unknown segment (404)", "POST", "segments/does-not-exist/export",
                 body={"channel": "email"}, checks=[status_test(404)]),
    make_request("Customer withdraws email consent (200)", "PUT", "consent/{{goldenId}}",
                 body={"purpose": "marketing_email", "granted": False, "source": "call_centre"}, checks=[
        status_test(200),
        'pm.test("email is now false", function () { pm.expect(pm.response.json().consent.marketing_email).to.eql(false); });',
    ]),
    make_request("Export on email again: that customer is gone", "POST", "segments/{{segmentId}}/export",
                 body={"channel": "email"}, checks=[
        'pm.test("202, or 422 if nobody is left", function () { pm.expect([202, 422]).to.include(pm.response.code); });',
        'if (pm.response.code === 202) { pm.test("fewer people than before", function () { pm.expect(pm.response.json().count).to.be.below(Number(pm.collectionVariables.get("exportCount"))); }); }',
    ]),
])

collection = {
    "info": {
        "name": "RET-CP-04 Customer segmentation & profiling API",
        "description": "Sprint 2 collection: all 7 endpoints of TDD section 14 plus /health. "
                       "Run folders 0-2, set goldenId (see README), then run folders 3-6.",
        "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
    },
    "variable": [
        {"key": "baseUrl", "value": "http://127.0.0.1:5000/api/v1"},
        {"key": "goldenId", "value": ""},
        {"key": "newGoldenId", "value": ""},
        {"key": "reviewId", "value": ""},
        {"key": "segmentId", "value": ""},
        {"key": "exportCount", "value": ""},
    ],
    "item": [health, ingest, review, golden, consent, segments, export],
}

output = Path(__file__).resolve().parent / "RET-CP-04.postman_collection.json"
output.write_text(json.dumps(collection, indent=2), encoding="utf-8")
print("written:", output)

# note: it builds postman/RET-CP-04.postman_collection.json so the collection always matches the API
# Run it from the project folder:   python postman/make_collection.py
# Every request carries its own Content-Type header, so the "Text vs JSON" mix-up cannot happen