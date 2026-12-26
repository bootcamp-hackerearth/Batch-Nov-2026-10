import json
import logging
import pytest

from app import create_app
from app.extensions import db
from app.models import SourceRecord, GoldenProfile, IdentityLink, MergeAudit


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


def post_lines(client, source, lines):
    # helper: lines can be dicts (turned into JSON) or plain strings
    body = "\n".join(l if isinstance(l, str) else json.dumps(l) for l in lines)
    return client.post(f"/api/v1/ingest/{source}", data=body,
                       content_type="application/x-ndjson")


def test_unknown_source_returns_400(client):
    response = post_lines(client, "whatsapp", [{"source_id": "1"}])
    assert response.status_code == 400
    assert "unknown source" in response.get_json()["error"]
    assert SourceRecord.query.count() == 0


def test_loads_and_normalises_a_record(client):
    response = post_lines(client, "pos", [{
        "source_id": "P1", "mobile": "098765 43210",
        "email": "  Ravi@Example.COM ", "name": "Ravi, Kumar.", "postcode": " 628 001 ",
    }])
    assert response.status_code == 200
    assert response.get_json() == {"loaded": 1, "rejected": 0, "reasons": []}

    saved = db.session.get(SourceRecord, ("pos", "P1"))
    assert saved.mobile_norm == "+919876543210"
    assert saved.email_norm == "ravi@example.com"
    assert saved.name_norm == "RAVI KUMAR"
    assert saved.postcode == "628001"

    # a new record always gets its own golden profile and one link
    assert GoldenProfile.query.count() == 1
    assert IdentityLink.query.count() == 1


def test_same_verified_email_merges(client):             # test case T-02
    post_lines(client, "pos", [{"source_id": "P1", "email": "ravi@example.com",
                                "email_verified": True, "name": "Ravi Kumar"}])
    post_lines(client, "ecom", [{"account_id": "E1", "email": "ravi@example.com",
                                 "email_verified": True, "name": "Totally Different"}])

    assert GoldenProfile.query.count() == 1
    assert IdentityLink.query.count() == 2

    link = db.session.get(IdentityLink, ("ecom", "E1"))
    assert link.match_rule == "email"
    assert float(link.score) == 1.0

    audit = MergeAudit.query.one()
    assert audit.action == "merge"
    assert audit.source_refs == [{"source_system": "ecom", "source_id": "E1"}]


def test_unverified_email_does_not_merge(client):
    post_lines(client, "pos", [{"source_id": "P1", "email": "ravi@example.com",
                                "email_verified": True}])
    post_lines(client, "ecom", [{"account_id": "E1", "email": "ravi@example.com"}])
    assert GoldenProfile.query.count() == 2
    assert MergeAudit.query.count() == 0


def test_same_mobile_merges(client):
    post_lines(client, "pos", [{"source_id": "P1", "mobile": "9876543210"}])
    post_lines(client, "ecom", [{"account_id": "E1", "phone": "+91 98765 43210"}])

    assert GoldenProfile.query.count() == 1
    link = db.session.get(IdentityLink, ("ecom", "E1"))
    assert link.match_rule == "mobile"


def test_name_alone_does_not_match(client):               # test case T-03
    post_lines(client, "pos", [
        {"source_id": "P1", "name": "Ravi Kumar", "mobile": "9876543210", "email": "a@x.com"},
        {"source_id": "P2", "name": "Ravi Kumar", "mobile": "9123456780", "email": "b@x.com"},
    ])
    assert GoldenProfile.query.count() == 2


def test_similar_name_same_postcode_goes_to_review_not_merge(client, caplog):
    with caplog.at_level(logging.INFO, logger="app"):
        post_lines(client, "pos", [
            {"source_id": "P1", "name": "Ravi Kumar", "postcode": "628001"},
            {"source_id": "P2", "name": "Ravi Kumarr", "postcode": "628001"},
        ])
    assert GoldenProfile.query.count() == 2         # not merged
    assert MergeAudit.query.count() == 0
    assert "review candidate" in caplog.text


def test_bad_lines_rejected_but_good_lines_still_load(client):
    response = post_lines(client, "pos", [
        {"source_id": "P1", "name": "Good One"},                       # line 1 ok
        "this is not json",                                            # line 2
        {"mobile": "9876543210"},                                      # line 3: no source_id
        {"source_id": "P4", "mobile": "12345"},                        # line 4: short mobile
        {"source_id": "P5", "email": "not-an-email"},                  # line 5: bad email
        {"source_id": "P6", "email": "x@y.com", "email_verified": "yes"},  # line 6
        {"source_id": "P7", "name": "Another Good"},                   # line 7 ok
    ])
    data = response.get_json()
    assert response.status_code == 200
    assert data["loaded"] == 2
    assert data["rejected"] == 5
    assert [r["line"] for r in data["reasons"]] == [2, 3, 4, 5, 6]
    assert SourceRecord.query.count() == 2


def test_loading_same_record_again_updates_it(client):
    post_lines(client, "pos", [{"source_id": "P1", "name": "Ravi Kumar"}])
    post_lines(client, "pos", [{"source_id": "P1", "name": "Ravi K Kumar"}])

    assert SourceRecord.query.count() == 1
    assert GoldenProfile.query.count() == 1
    assert IdentityLink.query.count() == 1
    assert db.session.get(SourceRecord, ("pos", "P1")).name_norm == "RAVI K KUMAR"


def test_empty_body_loads_nothing(client):
    response = post_lines(client, "pos", [])
    assert response.status_code == 200
    assert response.get_json() == {"loaded": 0, "rejected": 0, "reasons": []}


def test_unknown_url_returns_json_404(client):
    response = client.get("/api/v1/nothing-here")
    assert response.status_code == 404
    assert "error" in response.get_json()


def test_wrong_method_returns_json_405(client):
    response = client.get("/api/v1/ingest/pos")
    assert response.status_code == 405
    assert "error" in response.get_json()


# tests for POST /api/v1/ingest/{source}. Each test sends NDJSON text like Postman would.