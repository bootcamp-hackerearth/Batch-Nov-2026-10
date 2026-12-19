import json

import pytest
from sqlalchemy import func, select

from app.extensions import db
from app.models import (
    SourceRecord, GoldenProfile, IdentityLink, MergeAudit, ReviewQueue,
)
from app.services.matching import combine_score, decide
from app.services.normalise import normalise_mobile


# ---------- small helpers so each test stays short ----------

def count(model):
    # how many rows are in this table right now?
    return db.session.scalar(select(func.count()).select_from(model))


def post_lines(client, source, lines):
    # sends records to the ingest endpoint, one JSON record per line (NDJSON)
    body = "\n".join(l if isinstance(l, str) else json.dumps(l) for l in lines)
    return client.post(f"/api/v1/ingest/{source}", data=body,
                       content_type="application/x-ndjson")


def force_score(monkeypatch, value):
    # the real score can't reach 0.90 yet (we have no address or purchase data,
    # so those parts are stand-ins). To test the 0.92 / 0.80 / 0.60 rules we replace the
    # score calculation, only inside this one test, with a fixed number.
    monkeypatch.setattr("app.services.matching.combine_score",
                        lambda name_sim, address_sim, pattern_sim: value)


def ingest_similar_pair(client):
    # two records with nearly the same name and the SAME postcode, but no shared email/mobile
    post_lines(client, "pos", [{"source_id": "R1", "name": "Ravi Kumar", "postcode": "628001"}])
    post_lines(client, "pos", [{"source_id": "R2", "name": "Ravi Kumarr", "postcode": "628001"}])


# =====================================================================
# T-01  Mobile normalisation:  '098765 43210'  ->  +919876543210
# =====================================================================

def test_t01_mobile_is_stored_normalised(client):
    post_lines(client, "pos", [{"source_id": "P1", "mobile": "098765 43210", "name": "Ravi Kumar"}])

    # the clean number is saved on the raw record AND copied to the golden profile
    saved = db.session.get(SourceRecord, ("pos", "P1"))
    assert saved.mobile_norm == "+919876543210"
    golden = db.session.scalars(select(GoldenProfile)).one()
    assert golden.mobile == "+919876543210"


@pytest.mark.parametrize("raw, expected", [
    ("098765 43210", "+919876543210"),       # the exact T-01 input
    ("9876543210", "+919876543210"),         # plain 10 digits gets +91
    ("+91 98765 43210", "+919876543210"),    # already has the country code
    ("+91-98765-43210", "+919876543210"),    # dashes
    ("919876543210", "+919876543210"),       # country code without the plus
    ("0 98765 43210", "+919876543210"),      # leading zero and spaces
    ("(98765) 43210", "+919876543210"),      # brackets
    ("  98765.43210 ", "+919876543210"),     # dots and outer spaces
    ("+14155552671", "+14155552671"),        # a non-Indian number keeps its own code
    ("", None),                              # empty means "no mobile"
    ("   ", None),
    (None, None),
])
def test_t01_conversion_table(raw, expected):
    assert normalise_mobile(raw) == expected


@pytest.mark.parametrize("raw", ["12345", "98765 4321", "0", "+91 12345"])
def test_t01_short_numbers_are_rejected(raw):               # rule R-01: fewer than 10 digits
    with pytest.raises(ValueError):
        normalise_mobile(raw)


def test_t01_short_mobile_is_rejected_and_not_stored(client):
    response = post_lines(client, "pos", [{"source_id": "P9", "mobile": "12345", "name": "Short"}])

    body = response.get_json()
    assert body["loaded"] == 0
    assert body["rejected"] == 1
    assert "fewer than 10 digits" in body["reasons"][0]["error"]
    assert count(SourceRecord) == 0                 # nothing reached the database


def test_t01_ecom_phone_field_is_normalised_too(client):
    # e-commerce calls the field "phone" and the id "account_id"
    post_lines(client, "ecom", [{"account_id": "E1", "phone": "098765 43210"}])
    assert db.session.get(SourceRecord, ("ecom", "E1")).mobile_norm == "+919876543210"


# =============================================================================
# T-02  Deterministic link: same VERIFIED email, different names -> one profile
# =============================================================================

def test_t02_same_verified_email_different_names_merge(client):
    post_lines(client, "pos", [{"source_id": "P1", "name": "Ravi Kumar",
                                "email": "r@x.com", "email_verified": True}])
    post_lines(client, "ecom", [{"account_id": "E1", "name": "Totally Different",
                                 "email": "r@x.com", "email_verified": True}])

    assert count(GoldenProfile) == 1                # one golden profile
    link = db.session.get(IdentityLink, ("ecom", "E1"))
    assert link.match_rule == "email"               # and the rule used was "email"
    assert float(link.score) == 1.0
    assert db.session.get(IdentityLink, ("pos", "P1")).golden_id == link.golden_id


def test_t02_merge_is_written_to_the_audit_log(client):
    post_lines(client, "pos", [{"source_id": "P1", "email": "r@x.com", "email_verified": True}])
    post_lines(client, "ecom", [{"account_id": "E1", "email": "r@x.com", "email_verified": True}])

    audit = db.session.scalars(select(MergeAudit)).one()
    assert audit.action == "merge"
    assert audit.performed_by == "system"
    assert audit.source_refs == [{"source_system": "ecom", "source_id": "E1"}]


def test_t02_same_mobile_in_different_formats_merges(client):
    post_lines(client, "pos", [{"source_id": "P1", "mobile": "098765 43210"}])
    post_lines(client, "ecom", [{"account_id": "E1", "phone": "+91 98765-43210"}])

    assert count(GoldenProfile) == 1
    assert db.session.get(IdentityLink, ("ecom", "E1")).match_rule == "mobile"


def test_t02_email_must_be_verified_on_both_sides(client):      # rule R-02
    # pair A: one verified, one not.   pair B: neither verified.
    post_lines(client, "pos", [{"source_id": "A1", "email": "a@x.com", "email_verified": True}])
    post_lines(client, "ecom", [{"account_id": "A2", "email": "a@x.com"}])
    post_lines(client, "pos", [{"source_id": "B1", "email": "b@x.com"}])
    post_lines(client, "ecom", [{"account_id": "B2", "email": "b@x.com"}])

    assert count(GoldenProfile) == 4                # nobody merged
    assert count(MergeAudit) == 0


def test_t02_email_capitals_and_spaces_are_ignored(client):
    post_lines(client, "pos", [{"source_id": "P1", "email": "  RAVI@Example.COM ",
                                "email_verified": True}])
    post_lines(client, "ecom", [{"account_id": "E1", "email": "ravi@example.com",
                                 "email_verified": True}])
    assert count(GoldenProfile) == 1


def test_t02_ac02_verified_email_and_phone_merge_into_one(client):   # acceptance criterion AC-02
    shared = {"email": "r@x.com", "email_verified": True, "mobile": "9876543210"}
    post_lines(client, "pos", [dict(shared, source_id="P1")])
    post_lines(client, "ecom", [dict(shared, source_id="E1")])

    assert count(GoldenProfile) == 1
    assert count(IdentityLink) == 2


def test_t02_three_records_with_one_email_become_one_profile(client):
    for source, source_id in (("pos", "P1"), ("pos", "P2"), ("ecom", "E1")):
        post_lines(client, source, [{"source_id": source_id, "email": "r@x.com",
                                     "email_verified": True}])
    assert count(GoldenProfile) == 1
    assert count(IdentityLink) == 3


# =====================================================================
# T-03  Name alone does not match
# =====================================================================

def test_t03_same_name_different_contacts_stay_separate(client):
    post_lines(client, "pos", [
        {"source_id": "P1", "name": "Ravi Kumar", "mobile": "9876543210",
         "email": "a@x.com", "email_verified": True},
        {"source_id": "P2", "name": "Ravi Kumar", "mobile": "9123456780",
         "email": "b@x.com", "email_verified": True},
    ])

    assert count(GoldenProfile) == 2                # two golden profiles
    rules = set(db.session.scalars(select(IdentityLink.match_rule)).all())
    assert rules == {"manual"}                      # nobody was linked by email or mobile
    assert count(MergeAudit) == 0
    assert count(ReviewQueue) == 0                  # no postcode, so not even a "maybe"


def test_t03_same_name_and_postcode_goes_to_review_never_auto_merged(client):
    post_lines(client, "pos", [
        {"source_id": "P1", "name": "Ravi Kumar", "postcode": "628001",
         "mobile": "9876543210"},
        {"source_id": "P2", "name": "Ravi Kumar", "postcode": "628001",
         "mobile": "9123456780"},
    ])

    assert count(GoldenProfile) == 2                # still two people
    assert count(MergeAudit) == 0                   # nothing merged
    item = db.session.scalars(select(ReviewQueue)).one()
    assert float(item.score) == pytest.approx(0.80) # a human gets to decide
    assert item.status == "open"


# =====================================================================
# T-04  Probabilistic thresholds: 0.92 merged, 0.80 review, 0.60 nothing
# =====================================================================

@pytest.mark.parametrize("score, expected", [
    (0.92, "merge"),
    (0.90, "merge"),        # exactly on the line counts as merge
    (0.89, "review"),
    (0.80, "review"),
    (0.70, "review"),       # exactly on the lower line counts as review
    (0.69, "none"),
    (0.60, "none"),
])
def test_t04_score_decides_what_happens(score, expected):
    assert decide(score) == expected


def test_t04_thresholds_come_from_the_tdd_configuration(app):
    assert app.config["MATCH_AUTO_THRESHOLD"] == 0.90
    assert app.config["MATCH_REVIEW_THRESHOLD"] == 0.70
    assert app.config["NAME_SIM_MIN"] == 0.85


def test_t04_score_formula_weights():
    # score = 0.5 x name + 0.3 x address + 0.2 x purchase pattern
    assert combine_score(1.0, 1.0, 0.6) == pytest.approx(0.92)
    assert combine_score(1.0, 1.0, 0.0) == pytest.approx(0.80)
    assert combine_score(0.9, 0.5, 0.0) == pytest.approx(0.60)
    assert combine_score(1.0, 1.0, 1.0) == pytest.approx(1.0)


def test_t04_score_092_is_merged_automatically(client, monkeypatch):
    force_score(monkeypatch, 0.92)
    ingest_similar_pair(client)

    assert count(GoldenProfile) == 1                # merged
    link = db.session.get(IdentityLink, ("pos", "R2"))
    assert link.match_rule == "probabilistic"
    assert float(link.score) == pytest.approx(0.92)
    assert count(MergeAudit) == 1                   # and the merge was audited
    assert count(ReviewQueue) == 0                  # nobody needs to look at it


def test_t04_score_080_goes_to_the_review_queue(client, monkeypatch):
    force_score(monkeypatch, 0.80)
    ingest_similar_pair(client)

    assert count(GoldenProfile) == 2                # NOT merged
    item = db.session.scalars(select(ReviewQueue)).one()
    assert item.status == "open"
    assert float(item.score) == pytest.approx(0.80)
    assert count(MergeAudit) == 0


def test_t04_score_060_means_no_action(client, monkeypatch):
    force_score(monkeypatch, 0.60)
    ingest_similar_pair(client)

    assert count(GoldenProfile) == 2
    assert count(ReviewQueue) == 0                  # not even queued
    assert count(MergeAudit) == 0


def test_t04_names_that_are_too_different_are_never_candidates(client, monkeypatch):
    force_score(monkeypatch, 0.92)                  # even a "perfect" score must not help
    post_lines(client, "pos", [{"source_id": "R1", "name": "Ravi Kumar", "postcode": "628001"}])
    post_lines(client, "pos", [{"source_id": "R2", "name": "Sunita Rao", "postcode": "628001"}])

    assert count(GoldenProfile) == 2                # name similarity is below 0.85
    assert count(ReviewQueue) == 0


def test_t04_different_postcode_is_never_a_candidate(client, monkeypatch):
    force_score(monkeypatch, 0.92)
    post_lines(client, "pos", [{"source_id": "R1", "name": "Ravi Kumar", "postcode": "628001"}])
    post_lines(client, "pos", [{"source_id": "R2", "name": "Ravi Kumar", "postcode": "600001"}])

    assert count(GoldenProfile) == 2
    assert count(ReviewQueue) == 0



# note: acceptance tests T-01 to T-04 from the BRD (section 18).
# Every test name starts with its ID (t01, t02 ...) so I can run one group at a time:
#     python -m pytest -k t01 -v
# The "app" and "client" fixtures come from conftest.py.