from datetime import date, datetime
from decimal import Decimal
from uuid import uuid4

import pytest

import config
from models import (Consent, GoldenProfile, IdentityLink, MergeAudit,
                    ReviewItem, Segment, SourceRecord)

NOW = datetime(2026, 12, 2, 10, 0)


# ---- config (TDD Section 19) ----
def test_config_defaults():
    assert config.MATCH_AUTO_THRESHOLD == 0.90
    assert config.MATCH_REVIEW_THRESHOLD == 0.70
    assert config.NAME_SIM_MIN == 0.85
    assert config.REVIEW_AUTO_CLOSE_DAYS == 30
    assert config.MIN_MARKETING_AGE == 18
    assert config.DEFAULT_COUNTRY_CODE == "+91"


def test_review_threshold_is_below_auto_threshold():
    assert config.MATCH_REVIEW_THRESHOLD < config.MATCH_AUTO_THRESHOLD


# ---- SourceRecord ----
def test_source_record_key_and_defaults():
    r = SourceRecord("pos", "P1", email_norm="a@b.com")
    assert r.key == ("pos", "P1")
    assert r.email_verified is False


@pytest.mark.parametrize("system, source_id", [("web", "X1"), ("pos", "")])
def test_source_record_rejects_bad_input(system, source_id):
    with pytest.raises(ValueError):
        SourceRecord(system, source_id)


# ---- IdentityLink ----
def test_identity_link_score_is_rounded_to_3_places():
    link = IdentityLink(uuid4(), "pos", "P1", "email", 0.9876, NOW)
    assert link.score == Decimal("0.988")
    assert link.key == ("pos", "P1")


@pytest.mark.parametrize("system, rule, score", [
    ("web", "email", 1.0),
    ("pos", "guess", 1.0),
    ("pos", "email", 10),
])
def test_identity_link_rejects_bad_input(system, rule, score):
    with pytest.raises(ValueError):
        IdentityLink(uuid4(), system, "P1", rule, score, NOW)


# ---- GoldenProfile ----
def make_golden(**override):
    values = dict(golden_id=uuid4(), mobile="+919876543210", email="a@b.com",
                  name="ASHA NAIR", first_seen=date(2025, 1, 5),
                  last_seen=date(2026, 11, 1), total_spend_12m=12500.5,
                  visits_12m=14, favourite_category="Apparel")
    values.update(override)
    return GoldenProfile(**values)


def test_golden_profile_spend_is_rounded():
    assert make_golden().total_spend_12m == Decimal("12500.50")


@pytest.mark.parametrize("override", [
    {"visits_12m": -1},
    {"first_seen": date(2026, 12, 1), "last_seen": date(2026, 1, 1)},
    {"mobile": "9876543210"},
    {"total_spend_12m": 10 ** 10},
])
def test_golden_profile_rejects_bad_input(override):
    with pytest.raises(ValueError):
        make_golden(**override)


# ---- Consent ----
@pytest.mark.parametrize("purpose, source", [("marketing_fax", "web"), ("analytics", "fax")])
def test_consent_rejects_bad_input(purpose, source):
    with pytest.raises(ValueError):
        Consent(uuid4(), purpose, True, source, NOW)


# ---- Segment ----
def test_segment_valid():
    s = Segment(uuid4(), "Big", {"all": []}, "analyst", NOW, 5)
    assert s.member_count == 5


@pytest.mark.parametrize("name, rule, count", [("", {}, 0), ("x", [], 0), ("x", {}, -1)])
def test_segment_rejects_bad_input(name, rule, count):
    with pytest.raises(ValueError):
        Segment(uuid4(), name, rule, "analyst", NOW, count)


# ---- MergeAudit ----
REFS = [{"source_system": "pos", "source_id": "P1"}]


def test_merge_audit_valid():
    assert MergeAudit(uuid4(), "merge", uuid4(), REFS, "system", NOW).action == "merge"


@pytest.mark.parametrize("action, refs, who", [
    ("delete", REFS, "system"),
    ("merge", [], "system"),
    ("merge", REFS, ""),
])
def test_merge_audit_rejects_bad_input(action, refs, who):
    with pytest.raises(ValueError):
        MergeAudit(uuid4(), action, uuid4(), refs, who, NOW)


# ---- ReviewItem ----
def test_review_item_defaults_and_rounding():
    item = ReviewItem(uuid4(), ("pos", "P1"), ("ecom", "E1"), 0.7912, NOW)
    assert item.status == "open"
    assert item.score == Decimal("0.791")


def test_review_item_rejects_bad_status():
    with pytest.raises(ValueError):
        ReviewItem(uuid4(), ("pos", "P1"), ("ecom", "E1"), 0.75, NOW, status="maybe")