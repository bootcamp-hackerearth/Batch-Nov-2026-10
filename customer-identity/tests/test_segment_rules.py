from datetime import datetime
from uuid import uuid4

import pytest

from consent.consent import record_consent_change
from segments.rules import (SensitiveAttributeError, build_segment, evaluate_rule,
                            mask_name, validate_rule)


def test_validate_rule_accepts_good_rule(big_spender_rule):
    validate_rule(big_spender_rule)          # no error


@pytest.mark.parametrize("bad_rule", [
    {"all": []},
    {},
    [],
    {"all": [{"field": "total_spend_12m", "op": ">="}]},
    {"all": [{"field": "total_spend_12m", "op": "contains", "value": 5}]},
    {"all": [{"field": "total_spend_12m", "op": ">=", "value": "lots"}]},
    {"all": [{"field": "favourite_category", "op": ">", "value": "Apparel"}]},
    {"all": [{"field": "consent.marketing_fax", "op": "=", "value": True}]},
    {"all": [{"field": "consent.marketing_email", "op": "=", "value": "yes"}]},
    {"all": [{"field": "shoe_size", "op": "=", "value": 9}]},
])
def test_validate_rule_rejects_bad_rules(bad_rule):
    with pytest.raises(ValueError):
        validate_rule(bad_rule)


@pytest.mark.parametrize("field", ["religion", "health", "precise_location", "date_of_birth", "Religion"])
def test_r05_sensitive_attributes_rejected(field):
    with pytest.raises(SensitiveAttributeError, match="R-05"):
        validate_rule({"all": [{"field": field, "op": "=", "value": "x"}]})


def test_evaluate_rule(make_profile, big_spender_rule):
    p = make_profile(spend=12000)
    assert evaluate_rule(big_spender_rule, p, {"marketing_email": True}) is True
    assert evaluate_rule(big_spender_rule, p, {"marketing_email": False}) is False
    poor = make_profile(spend=9999)
    assert evaluate_rule(big_spender_rule, poor, {"marketing_email": True}) is False


def test_evaluate_rule_text_ignores_case(make_profile):
    rule = {"all": [{"field": "favourite_category", "op": "=", "value": "apparel"}]}
    assert evaluate_rule(rule, make_profile(category="Apparel"), {}) is True
    assert evaluate_rule(rule, make_profile(category="Grocery"), {}) is False


def test_mask_name():
    assert mask_name("ASHA NAIR") == "A**** N****"
    assert mask_name("MEERA") == "M****"


def test_build_segment_preview(make_profile, now):
    rule = {"all": [
        {"field": "total_spend_12m", "op": ">=", "value": 10000},
        {"field": "favourite_category", "op": "=", "value": "Apparel"},
        {"field": "consent.marketing_email", "op": "=", "value": True},
    ]}
    p1 = make_profile("ASHA NAIR", 12500.50, "Apparel")      # qualifies
    p2 = make_profile("RAVI KUMAR", 15000, "Apparel")        # no email consent
    p3 = make_profile("MEERA JOSE", 9000, "Apparel")         # spend too low
    p4 = make_profile("JOHN MATHEW", 20000, "Grocery")       # wrong category
    p5 = make_profile("ANU THOMAS", 10000, "Apparel")        # exactly 10000, qualifies
    history = []
    for p in (p1, p3, p4, p5):
        record_consent_change(history, p.golden_id, "marketing_email", True, "web", datetime(2026, 11, 1))
    record_consent_change(history, p2.golden_id, "marketing_email", False, "web", datetime(2026, 11, 1))

    preview = build_segment("High-spend Apparel", rule, "analyst1", [p1, p2, p3, p4, p5], history, now)
    assert preview.segment.member_count == 2
    assert preview.samples == ["A**** N****", "A**** T****"]
    assert preview.member_ids == [p1.golden_id, p5.golden_id]


def test_build_segment_shows_at_most_five_samples(make_profile, big_spender_rule, now):
    profiles = [make_profile(f"PERSON {i}") for i in range(8)]
    history = []
    for p in profiles:
        record_consent_change(history, p.golden_id, "marketing_email", True, "web", datetime(2026, 11, 1))
    preview = build_segment("Big", big_spender_rule, "analyst", profiles, history, now)
    assert preview.segment.member_count == 8
    assert len(preview.samples) == 5