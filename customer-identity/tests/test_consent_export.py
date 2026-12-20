import json

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import GoldenProfile, IdentityLink, MergeAudit, Consent, Segment, SourceRecord
from app.services.segment_rules import count_members, export_rows, sample_members


# ---------- small helpers so each test stays short ----------

def count(model):
    return db.session.scalar(select(func.count()).select_from(model))


def cond(field, op, value):
    return {"field": field, "op": op, "value": value}


APPAREL_RULE = {"all": [cond("favourite_category", "=", "Apparel")]}
EMAIL_RULE = {"all": [cond("consent.marketing_email", "=", True)]}


def post_lines(client, source, lines):
    body = "\n".join(l if isinstance(l, str) else json.dumps(l) for l in lines)
    return client.post(f"/api/v1/ingest/{source}", data=body,
                       content_type="application/x-ndjson")


def make_customer(name, spend=0, category="Apparel", age_band=None):
    golden = GoldenProfile(name=name, total_spend_12m=spend,
                           favourite_category=category, age_band=age_band)
    db.session.add(golden)
    db.session.commit()
    return golden


def put_consent(client, golden_id, purpose="marketing_email", granted=True, source="web"):
    return client.put(f"/api/v1/consent/{golden_id}",
                      json={"purpose": purpose, "granted": granted, "source": source})


def create_segment(client, rule, name="Test segment"):
    return client.post("/api/v1/segments", json={"name": name, "rule_json": rule})


def export(client, segment_id, channel="email"):
    return client.post(f"/api/v1/segments/{segment_id}/export", json={"channel": channel})


def unmerge(client, golden_id, source_system="ecom", source_id="B", reason="different person"):
    return client.post(f"/api/v1/golden/{golden_id}/unmerge",
                       json={"source_system": source_system, "source_id": source_id,
                             "reason": reason})


def make_three_link_profile(client):
    # A (pos), B (ecom) and C (loyalty) all end up in ONE golden profile:
    # B joins A by the same verified email, C joins A by the same mobile.
    post_lines(client, "pos", [{"source_id": "A", "name": "Ravi Kumar", "email": "r@x.com",
                                "email_verified": True, "mobile": "9876543210"}])
    post_lines(client, "ecom", [{"account_id": "B", "name": "Rajesh Other", "email": "r@x.com",
                                 "email_verified": True, "phone": "9123456780"}])
    post_lines(client, "loyalty", [{"member_id": "C", "name": "Ravi Kumar",
                                    "mobile": "9876543210"}])
    return db.session.get(IdentityLink, ("pos", "A")).golden_id


# ========================================================================
# T-05  Unmerge: profile with 3 links, unmerge one
#       -> two profiles, each recalculated, merge_audit has an unmerge row
# =========================================================================

def test_t05_unmerge_one_of_three_links(client):
    golden_id = make_three_link_profile(client)
    assert count(GoldenProfile) == 1
    assert count(IdentityLink) == 3

    # make the stored values stale on purpose, so a REAL recalculation is visible
    profile = db.session.get(GoldenProfile, golden_id)
    profile.name, profile.mobile, profile.email = "STALE NAME", "+910000000000", "stale@x.com"
    db.session.commit()

    response = unmerge(client, golden_id)
    assert response.status_code == 200
    new_id = response.get_json()["new_golden_id"]

    # two golden profiles, each rebuilt from only the records it now owns
    assert count(GoldenProfile) == 2
    old = db.session.get(GoldenProfile, golden_id)
    new = db.session.get(GoldenProfile, new_id)
    assert (old.name, old.mobile, old.email) == ("RAVI KUMAR", "+919876543210", "r@x.com")
    assert (new.name, new.mobile, new.email) == ("RAJESH OTHER", "+919123456780", "r@x.com")

    # merge_audit has an unmerge row
    audit = db.session.scalars(
        select(MergeAudit).where(MergeAudit.action == "unmerge")).one()
    assert audit.golden_id == golden_id
    assert audit.source_refs[0]["source_id"] == "B"
    assert audit.source_refs[0]["new_golden_id"] == new_id


def test_t05_each_profile_ends_up_with_the_right_links(client):
    golden_id = make_three_link_profile(client)
    new_id = unmerge(client, golden_id).get_json()["new_golden_id"]

    rows = db.session.execute(
        select(IdentityLink.golden_id, func.count()).group_by(IdentityLink.golden_id)
    ).all()
    assert dict(rows) == {golden_id: 2, new_id: 1}


def test_t05_unmerge_keeps_the_raw_records(client):
    golden_id = make_three_link_profile(client)
    unmerge(client, golden_id)

    assert count(SourceRecord) == 3                 # nothing was deleted
    assert db.session.get(SourceRecord, ("ecom", "B")).email_norm == "r@x.com"


def test_t05_a_profile_can_never_be_unmerged_down_to_zero(client):
    golden_id = make_three_link_profile(client)
    assert unmerge(client, golden_id, "ecom", "B").status_code == 200
    assert unmerge(client, golden_id, "loyalty", "C").status_code == 200

    last = unmerge(client, golden_id, "pos", "A")       # A is now the only link left
    assert last.status_code == 422
    assert count(GoldenProfile) == 3


# ================================================================================
# T-06  Consent removal: withdraw marketing_email -> removed from the segment
#       (membership is recalculated from the CURRENT consent every time, so the
#        removal is immediate, well inside the 24 hours; no test clock is needed)
# =================================================================================

def test_t06_withdrawal_removes_customer_from_every_segment(client):
    customer = make_customer("RAVI KUMAR", 5000)
    assert put_consent(client, customer.golden_id, "marketing_email", True).status_code == 200

    rule_two = {"all": [cond("consent.marketing_email", "=", True),
                        cond("total_spend_12m", ">=", 1000)]}
    first = create_segment(client, EMAIL_RULE, "one").get_json()
    second = create_segment(client, rule_two, "two").get_json()
    assert first["member_count"] == 1
    assert second["member_count"] == 1

    response = put_consent(client, customer.golden_id, "marketing_email", False, "web")
    assert response.status_code == 200
    assert response.get_json()["consent"]["marketing_email"] is False

    # recalculate every saved segment from its stored rule: the customer is gone from ALL
    for segment in db.session.scalars(select(Segment)).all():
        assert count_members(segment.rule_json) == 0
    assert export(client, first["segment_id"], "email").status_code == 422


def test_t06_withdrawal_is_recorded_with_source_and_time(client):
    customer = make_customer("A")
    put_consent(client, customer.golden_id, "marketing_email", True, "web")
    put_consent(client, customer.golden_id, "marketing_email", False, "call_centre")

    rows = db.session.scalars(select(Consent).order_by(Consent.consent_id)).all()
    assert [row.granted for row in rows] == [True, False]     # history kept, nothing overwritten
    assert rows[-1].source == "call_centre"
    assert rows[-1].changed_at is not None


def test_t06_other_channels_are_not_affected(client):
    customer = make_customer("A")
    put_consent(client, customer.golden_id, "marketing_email", True)
    put_consent(client, customer.golden_id, "marketing_sms", True)
    put_consent(client, customer.golden_id, "marketing_email", False)     # only email withdrawn

    sms_rule = {"all": [cond("consent.marketing_sms", "=", True)]}
    assert count_members(EMAIL_RULE) == 0
    assert count_members(sms_rule) == 1

    segment_id = create_segment(client, APPAREL_RULE).get_json()["segment_id"]
    assert export(client, segment_id, "sms").get_json()["count"] == 1
    assert export(client, segment_id, "email").status_code == 422


def test_t06_granting_again_brings_the_customer_back(client):
    customer = make_customer("A")
    put_consent(client, customer.golden_id, "marketing_email", True)
    put_consent(client, customer.golden_id, "marketing_email", False)
    assert count_members(EMAIL_RULE) == 0

    put_consent(client, customer.golden_id, "marketing_email", True)      # the latest word wins
    assert count_members(EMAIL_RULE) == 1


def test_t06_segment_without_a_consent_rule_still_blocks_the_export(client):
    # the recipe says nothing about consent, so the customer stays in the GROUP,
    # but the export filter guarantees they are never contacted (open question for the mentor)
    customer = make_customer("A")
    put_consent(client, customer.golden_id, "marketing_email", True)
    segment_id = create_segment(client, APPAREL_RULE).get_json()["segment_id"]

    put_consent(client, customer.golden_id, "marketing_email", False)
    assert count_members(APPAREL_RULE) == 1

    response = export(client, segment_id, "email")
    assert response.status_code == 422
    assert response.get_json()["details"]["segment_members"] == 1
    assert response.get_json()["details"]["exportable"] == 0


# ===============================================================================
# T-07  Export filter: 100 members, 30 without marketing_email -> export count 70
# ===============================================================================

def make_hundred_customers():
    # customers 0-69: email yes | 70-79: yes, then withdrew | 80-99: never asked
    customers = [GoldenProfile(name=f"CUSTOMER {i}", favourite_category="Apparel")
                 for i in range(100)]
    db.session.add_all(customers)
    db.session.commit()
    ids = [customer.golden_id for customer in customers]

    db.session.add_all([Consent(golden_id=i, purpose="marketing_email", granted=True, source="web")
                        for i in ids[:80]])
    db.session.flush()                      # these rows get the lower consent_ids...
    db.session.add_all([Consent(golden_id=i, purpose="marketing_email", granted=False,
                                source="call_centre") for i in ids[70:80]])
    db.session.commit()                     # ...so the withdrawals are the "latest" rows
    return ids


def test_t07_export_count_is_70(client):
    make_hundred_customers()
    created = create_segment(client, APPAREL_RULE).get_json()
    assert created["member_count"] == 100

    response = export(client, created["segment_id"], "email")
    assert response.status_code == 202
    assert response.get_json()["count"] == 70


def test_t07_exported_customers_are_exactly_the_ones_who_agreed(client):
    ids = make_hundred_customers()
    rows = export_rows(APPAREL_RULE, "email")

    assert len(rows) == 70
    assert {row["golden_id"] for row in rows} == set(ids[:70])      # none of the 30


def test_t07_each_channel_has_its_own_count(client):
    ids = make_hundred_customers()
    db.session.add_all([Consent(golden_id=i, purpose="marketing_sms", granted=True, source="app")
                        for i in ids[:40]])
    db.session.commit()
    segment_id = create_segment(client, APPAREL_RULE).get_json()["segment_id"]

    assert export(client, segment_id, "sms").get_json()["count"] == 40
    assert export(client, segment_id, "whatsapp").status_code == 422     # nobody agreed


# =====================================================================
# T-08  Under-18 exclusion (rule R-07): age band under 18 -> not in membership
# =====================================================================

def make_minor_and_adults():
    minor = make_customer("MINOR ONE", 5000, "Apparel", age_band="under_18")
    adult = make_customer("ADULT ONE", 5000, "Apparel", age_band="25_34")
    unknown = make_customer("UNKNOWN AGE", 5000, "Apparel")
    for person in (minor, adult, unknown):
        db.session.add(Consent(golden_id=person.golden_id, purpose="marketing_email",
                               granted=True, source="web"))
    db.session.commit()
    return minor, adult, unknown


def test_t08_profile_under_18_is_not_in_segment_membership(client):
    minor, adult, unknown = make_minor_and_adults()
    minor_id = minor.golden_id

    assert count_members(APPAREL_RULE) == 2             # the minor matches the rule but is left out
    sample_ids = {s["golden_id"] for s in sample_members(APPAREL_RULE)}
    assert len(sample_ids) == 2
    assert minor_id not in sample_ids

    created = create_segment(client, APPAREL_RULE).get_json()
    assert created["member_count"] == 2


def test_t08_under_18_is_never_exported_even_with_consent(client):
    minor, adult, unknown = make_minor_and_adults()
    minor_id = minor.golden_id
    segment_id = create_segment(client, APPAREL_RULE).get_json()["segment_id"]

    response = export(client, segment_id, "email")
    assert response.status_code == 202
    assert response.get_json()["count"] == 2            # all 3 agreed, only 2 are adults
    assert minor_id not in {row["golden_id"] for row in export_rows(APPAREL_RULE, "email")}


def test_t08_every_adult_age_band_is_kept(client):
    for band in ("18_24", "25_34", "35_44", "45_54", "55_plus"):
        make_customer(f"BAND {band}", 100, "Gold", age_band=band)
    make_customer("A MINOR", 100, "Gold", age_band="under_18")

    gold_rule = {"all": [cond("favourite_category", "=", "Gold")]}
    assert count_members(gold_rule) == 5                # 6 customers, the minor is the only one out


def test_t08_exclusion_applies_to_every_segment(client):
    minor, adult, unknown = make_minor_and_adults()
    minor_id = minor.golden_id

    rules = [
        APPAREL_RULE,                                           # no consent condition
        EMAIL_RULE,                                             # consent condition
        {"all": [cond("total_spend_12m", ">=", 1000)]},         # spend condition
    ]
    for rule in rules:
        assert count_members(rule) == 2
        assert minor_id not in {s["golden_id"] for s in sample_members(rule)}


def test_t08_age_band_values_are_checked_by_the_table(app):
    db.session.add(GoldenProfile(name="X", age_band="kid"))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_t08_rules_cannot_use_age_band_to_target_minors(client):
    response = create_segment(client, {"all": [cond("age_band", "=", "under_18")]})
    assert response.status_code == 422
    assert "unknown field" in response.get_json()["details"]["all[0].field"]


def test_t08_merging_keeps_the_under_18_flag(client):
    post_lines(client, "pos", [{"source_id": "R1", "name": "Ravi Kumar", "postcode": "628001"}])
    post_lines(client, "pos", [{"source_id": "R2", "name": "Ravi Kumarr", "postcode": "628001"}])
    review_id = client.get("/api/v1/review-queue").get_json()[0]["id"]

    new_profile_id = db.session.get(IdentityLink, ("pos", "R2")).golden_id
    db.session.get(GoldenProfile, new_profile_id).age_band = "under_18"
    db.session.commit()

    response = client.post(f"/api/v1/review-queue/{review_id}/decision",
                           json={"decision": "merge", "reviewer": "priya"})
    assert response.status_code == 200

    survivor = db.session.scalars(select(GoldenProfile)).one()
    assert survivor.age_band == "under_18"              # a minor never becomes "adult" by merging


def test_t08_unmerge_copies_the_age_band_to_the_new_profile(client):
    golden_id = make_three_link_profile(client)
    db.session.get(GoldenProfile, golden_id).age_band = "under_18"
    db.session.commit()

    new_id = unmerge(client, golden_id).get_json()["new_golden_id"]
    assert db.session.get(GoldenProfile, new_id).age_band == "under_18"
    assert db.session.get(GoldenProfile, golden_id).age_band == "under_18"



# note: acceptance tests T-05 to T-08
# Run one group at a time with:   python -m pytest -k t06 -v
# The "app" and "client" fixtures come from conftest.py