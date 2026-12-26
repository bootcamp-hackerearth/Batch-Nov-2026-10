import sqlite3
from datetime import date

import pytest
from sqlalchemy import event, func, select
from sqlalchemy.engine import Engine

from app import create_app
from app.extensions import db
from app.models import GoldenProfile, Consent, Segment
from app.services.segment_rules import validate_rule, export_rows, mask_name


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


# ---------- small helpers so each test stays short ----------

def count(model):
    return db.session.scalar(select(func.count()).select_from(model))


def cond(field, op, value):
    return {"field": field, "op": op, "value": value}


def apparel_rule():
    return {"all": [cond("favourite_category", "=", "Apparel")]}


# the example from the TDD: spend >= 10000 AND category = Apparel AND email consent = true
RULE_FULL = {"all": [
    cond("total_spend_12m", ">=", 10000),
    cond("favourite_category", "=", "Apparel"),
    cond("consent.marketing_email", "=", True),
]}


def make_customer(name, spend=0, category=None, visits=0, last_seen=None):
    golden = GoldenProfile(name=name, total_spend_12m=spend, favourite_category=category,
                           visits_12m=visits, last_seen=last_seen)
    db.session.add(golden)
    db.session.commit()
    return golden


def set_consent(golden, purpose, granted):
    # each call adds a NEW row, so the last call is the "current" consent
    db.session.add(Consent(golden_id=golden.golden_id, purpose=purpose,
                           granted=granted, source="web"))
    db.session.commit()


def create_segment(client, rule, name="Test segment"):
    return client.post("/api/v1/segments", json={"name": name, "rule_json": rule})


def export(client, segment_id, channel="email"):
    return client.post(f"/api/v1/segments/{segment_id}/export", json={"channel": channel})


def make_scenario():
    # 7 customers match RULE_FULL, plus 4 "near misses" that must NOT match
    for i in range(7):
        golden = make_customer(f"CUSTOMER {i}", 15000, "Apparel")
        set_consent(golden, "marketing_email", True)

    low = make_customer("LOW SPENDER", 5000, "Apparel")                 # spends too little
    set_consent(low, "marketing_email", True)
    other = make_customer("GROCERY FAN", 20000, "Grocery")              # wrong category
    set_consent(other, "marketing_email", True)
    make_customer("NO CONSENT", 20000, "Apparel")                       # never asked
    withdrawn = make_customer("WITHDRAWN", 20000, "Apparel")            # said yes, then no
    set_consent(withdrawn, "marketing_email", True)
    set_consent(withdrawn, "marketing_email", False)


def make_email_segment(client):
    # 10 Apparel customers. Email: 7 yes, 1 yes-then-no, 2 never asked. SMS: 2 yes.
    customers = [make_customer(f"MEMBER {i}", 1000, "Apparel") for i in range(10)]
    for golden in customers[:7]:
        set_consent(golden, "marketing_email", True)
    set_consent(customers[7], "marketing_email", True)
    set_consent(customers[7], "marketing_email", False)
    for golden in customers[:2]:
        set_consent(golden, "marketing_sms", True)
    segment_id = create_segment(client, apparel_rule()).get_json()["segment_id"]
    return segment_id, customers


# ---------- 1) rule checking (plain functions, no database needed) ----------

def test_tdd_example_rule_is_valid():
    assert validate_rule(RULE_FULL) == {}


def test_rule_needs_a_list_of_conditions():
    for bad in ({}, {"all": []}, {"all": "x"}, {"any": [cond("visits_12m", ">", 1)]}):
        assert "rule_json" in validate_rule(bad)


def test_only_all_is_supported():
    rule = {"all": [cond("visits_12m", ">", 1)], "any": [cond("visits_12m", "<", 9)]}
    assert "rule_json" in validate_rule(rule)


def test_unknown_field_rejected():
    errors = validate_rule({"all": [cond("shoe_size", "=", 42)]})
    assert "unknown field" in errors["all[0].field"]


@pytest.mark.parametrize("field", ["health", "religion", "precise_location", "date_of_birth"])
def test_sensitive_attributes_rejected(field):                     # rule R-05
    errors = validate_rule({"all": [cond(field, "=", "x")]})
    assert "sensitive" in errors["all[0].field"]


def test_contact_fields_cannot_be_used_for_targeting():
    for field in ("mobile", "email", "name"):
        errors = validate_rule({"all": [cond(field, "=", "x")]})
        assert "unknown field" in errors["all[0].field"]


def test_text_field_only_allows_equals_and_not_equals():
    errors = validate_rule({"all": [cond("favourite_category", ">", "A")]})
    assert "all[0].op" in errors


def test_number_field_needs_a_real_number():
    assert "all[0].value" in validate_rule({"all": [cond("total_spend_12m", ">", "100")]})
    assert "all[0].value" in validate_rule({"all": [cond("total_spend_12m", ">", True)]})


def test_date_field_needs_iso_date():
    assert "all[0].value" in validate_rule({"all": [cond("last_seen", ">=", "19-12-2026")]})
    assert validate_rule({"all": [cond("last_seen", ">=", "2026-06-01")]}) == {}


def test_consent_condition_rules():
    assert "all[0].field" in validate_rule({"all": [cond("consent.telepathy", "=", True)]})
    assert "all[0].op" in validate_rule({"all": [cond("consent.analytics", ">", True)]})
    assert "all[0].value" in validate_rule({"all": [cond("consent.analytics", "=", "yes")]})


def test_unknown_operator_rejected():
    assert "all[0].op" in validate_rule({"all": [cond("visits_12m", "~", 3)]})


def test_every_problem_is_reported_together():
    rule = {"all": [cond("religion", "=", "x"), cond("visits_12m", "between", 3)]}
    assert set(validate_rule(rule)) == {"all[0].field", "all[1].op"}


def test_mask_name():
    assert mask_name("RAVI KUMAR") == "R*** K***"
    assert mask_name(None) is None


# ---------- 2) POST /segments ----------

def test_create_segment_returns_count_and_masked_samples(client):
    make_scenario()
    response = create_segment(client, RULE_FULL)

    assert response.status_code == 201
    body = response.get_json()
    assert len(body["segment_id"]) == 36
    assert body["member_count"] == 7                   # only the 7 real matches
    assert len(body["samples"]) == 5                   # five samples, as in the TDD

    sample = body["samples"][0]
    assert set(sample) == {"golden_id", "name", "favourite_category",
                           "total_spend_12m", "visits_12m"}   # no email, no mobile
    assert "***" in sample["name"]
    assert "CUSTOMER" not in sample["name"]            # the name is masked


def test_segment_row_is_saved(client):
    make_scenario()
    create_segment(client, RULE_FULL, name="  Big apparel spenders  ")

    segment = db.session.scalars(select(Segment)).one()
    assert segment.name == "Big apparel spenders"      # trimmed
    assert segment.rule_json == RULE_FULL
    assert segment.member_count == 7
    assert segment.last_refreshed is not None


def test_invalid_rule_returns_422_and_saves_nothing(client):
    response = create_segment(client, {"all": [cond("shoe_size", "=", 42)]})
    assert response.status_code == 422
    assert "all[0].field" in response.get_json()["details"]
    assert count(Segment) == 0


def test_sensitive_attribute_returns_422(client):               # rule R-05
    response = create_segment(client, {"all": [cond("religion", "=", "x")]})
    assert response.status_code == 422
    assert "sensitive" in response.get_json()["details"]["all[0].field"]
    assert count(Segment) == 0


def test_missing_name_and_rule_return_422(client):
    response = client.post("/api/v1/segments", json={})
    assert response.status_code == 422
    assert set(response.get_json()["details"]) == {"name", "rule_json"}


def test_create_body_not_json_returns_400(client):
    response = client.post("/api/v1/segments", data="not json", content_type="text/plain")
    assert response.status_code == 400


def test_segment_with_no_matches_is_allowed(client):
    make_customer("SOMEONE", 100, "Apparel")
    response = create_segment(client, {"all": [cond("favourite_category", "=", "Gold")]})
    assert response.status_code == 201
    assert response.get_json()["member_count"] == 0
    assert response.get_json()["samples"] == []


def test_withdrawn_consent_leaves_the_segment(client):
    stays = make_customer("STAYS")
    set_consent(stays, "marketing_email", True)
    leaves = make_customer("LEAVES")
    set_consent(leaves, "marketing_email", True)
    set_consent(leaves, "marketing_email", False)       # the latest word wins

    response = create_segment(client, {"all": [cond("consent.marketing_email", "=", True)]})
    assert response.get_json()["member_count"] == 1


def test_never_asked_customer_matches_neither_yes_nor_no(client):
    make_customer("NEVER ASKED")
    yes = create_segment(client, {"all": [cond("consent.marketing_email", "=", True)]})
    no = create_segment(client, {"all": [cond("consent.marketing_email", "=", False)]})
    assert yes.get_json()["member_count"] == 0
    assert no.get_json()["member_count"] == 0


def test_date_rule(client):
    make_customer("RECENT", last_seen=date(2026, 12, 1))
    make_customer("OLD", last_seen=date(2026, 1, 1))
    make_customer("NEVER SEEN")
    response = create_segment(client, {"all": [cond("last_seen", ">=", "2026-06-01")]})
    assert response.get_json()["member_count"] == 1


def test_two_consent_conditions_together(client):
    both = make_customer("BOTH")
    set_consent(both, "marketing_email", True)
    set_consent(both, "marketing_sms", True)
    only_email = make_customer("ONLY EMAIL")
    set_consent(only_email, "marketing_email", True)
    only_sms = make_customer("ONLY SMS")
    set_consent(only_sms, "marketing_sms", True)

    rule = {"all": [cond("consent.marketing_email", "=", True),
                    cond("consent.marketing_sms", "=", True)]}
    assert create_segment(client, rule).get_json()["member_count"] == 1


# ---------- 3) POST /segments/<id>/export ----------

def test_export_only_includes_customers_who_agreed_on_the_channel(client):    # test case T-07 idea
    segment_id, _ = make_email_segment(client)

    response = export(client, segment_id, "email")
    assert response.status_code == 202
    body = response.get_json()
    assert body["count"] == 7                  # 10 members, 3 have no email consent
    assert len(body["export_id"]) == 36

    # exporting is read-only: the saved segment row did not change
    assert db.session.get(Segment, segment_id).member_count == 10


def test_export_uses_the_consent_of_the_chosen_channel(client):
    segment_id, _ = make_email_segment(client)
    assert export(client, segment_id, "sms").get_json()["count"] == 2


def test_export_returns_422_when_consent_removes_everyone(client):
    segment_id, _ = make_email_segment(client)
    response = export(client, segment_id, "whatsapp")
    assert response.status_code == 422
    assert "consent" in response.get_json()["error"]
    assert response.get_json()["details"] == {
        "segment_members": 10,
        "exportable": 0,
        "required_consent": "marketing_whatsapp",
    }


def test_export_of_empty_segment_returns_422(client):
    make_customer("SOMEONE", 100, "Apparel")
    segment_id = create_segment(client, {"all": [cond("favourite_category", "=", "Gold")]}
                                ).get_json()["segment_id"]
    response = export(client, segment_id)
    assert response.status_code == 422
    assert "no members" in response.get_json()["error"]
    assert response.get_json()["details"]["segment_members"] == 0


def test_export_unknown_segment_returns_404(client):
    response = export(client, "does-not-exist")
    assert response.status_code == 404


def test_export_invalid_or_missing_channel_returns_422(client):
    segment_id, _ = make_email_segment(client)
    assert "channel" in export(client, segment_id, "fax").get_json()["details"]

    missing = client.post(f"/api/v1/segments/{segment_id}/export", json={})
    assert missing.status_code == 422
    assert "channel" in missing.get_json()["details"]


def test_export_body_not_json_returns_400(client):
    segment_id, _ = make_email_segment(client)
    response = client.post(f"/api/v1/segments/{segment_id}/export",
                           data="not json", content_type="text/plain")
    assert response.status_code == 400


def test_export_rows_contain_only_golden_id_and_channel(client):               # rule R-06
    make_email_segment(client)
    rows = export_rows(apparel_rule(), "email")
    assert len(rows) == 7
    for row in rows:
        assert set(row) == {"golden_id", "channel"}
        assert row["channel"] == "email"


def test_withdrawal_after_creation_is_honoured_at_export(client):
    segment_id, customers = make_email_segment(client)
    assert export(client, segment_id, "email").get_json()["count"] == 7

    set_consent(customers[0], "marketing_email", False)      # customer withdraws today
    assert export(client, segment_id, "email").get_json()["count"] == 6



# note: tests for segment rules, POST /segments and POST /segments/<id>/export