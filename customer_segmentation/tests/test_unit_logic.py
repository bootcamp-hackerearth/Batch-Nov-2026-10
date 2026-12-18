"""Pure-Python tests: no database, no Flask."""
from types import SimpleNamespace

import pytest

from app.exceptions import UnprocessableError
from ingest.normalise import age_band, normalise_email, normalise_mobile, normalise_name
from matching.deterministic import deterministic_match
from matching.probabilistic import (candidate_pairs, decide, evaluate, jaro_winkler,
                                    probabilistic_match)
from segments.rules import marketing_eligible, rule_matches, validate_rules


def rec(sid, system="pos", **kw):
    base = dict(source_system=system, source_id=sid, mobile_norm=None, email_norm=None,
                email_verified=False, name_norm="priya sharma", postcode="641001")
    base.update(kw)
    return SimpleNamespace(**base)


@pytest.mark.parametrize("raw,expected", [
    ("98765 43210", "+919876543210"),
    ("+91 98765-43210", "+919876543210"),
    ("09876543210", "+919876543210"),
    ("919876543210", "+919876543210"),
    ("123", None),
    ("", None),
    (None, None),
])
def test_mobile_normalisation(raw, expected):
    assert normalise_mobile(raw) == expected


def test_other_normalisers():
    assert normalise_email("  Priya.S@Gmail.COM ") == "priya.s@gmail.com"
    assert normalise_email("not-an-email") is None
    assert normalise_name("  PRIYA   Sharma! ") == "priya sharma"
    assert [age_band(a) for a in (16, 18, 29, 41, 60)] == ["<18", "18-24", "25-34", "35-44", "55+"]
    assert age_band(None) is None


def test_deterministic_rules():
    a, b = rec("1", mobile_norm="+919876543210"), rec("2", "ecommerce", mobile_norm="+919876543210")
    assert deterministic_match(a, b) == (1.0, "mobile")
    a, b = rec("1", email_norm="x@y.com"), rec("2", "ecommerce", email_norm="x@y.com")
    assert deterministic_match(a, b) is None                       # email not verified
    a.email_verified = b.email_verified = True
    assert deterministic_match(a, b) == (1.0, "verified_email")


def test_name_alone_never_matches():
    a, b = rec("1", postcode="111111"), rec("2", "ecommerce", postcode="222222")
    assert evaluate(a, b) is None
    a, b = rec("1", postcode=""), rec("2", "ecommerce", postcode="")
    assert evaluate(a, b) is None


@pytest.mark.parametrize("score,expected", [
    (1.00, "auto"), (0.95, "auto"), (0.90, "auto"),
    (0.89, "review"), (0.80, "review"), (0.70, "review"),
    (0.69, "none"), (0.10, "none"),
])
def test_probabilistic_thresholds(score, expected):
    assert decide((score, "probabilistic")) == expected


def test_deterministic_result_is_always_auto_and_none_is_none():
    assert decide((1.0, "mobile")) == "auto"
    assert decide(None) == "none"


def test_probabilistic_score_bands():
    a = rec("1", email_norm="priya@x.com")
    assert probabilistic_match(a, rec("2", "ecommerce", email_norm="p@y.com"))[0] == 0.8
    assert probabilistic_match(a, rec("2", "ecommerce", email_norm="priya@y.com"))[0] == 1.0


def test_candidate_pairs_generator_and_blocked():
    a, b = rec("1", mobile_norm="+911234567890"), rec("2", "ecommerce", mobile_norm="+911234567890")
    pairs = list(candidate_pairs([a, b]))
    assert len(pairs) == 1 and pairs[0][3] == "auto"
    assert list(candidate_pairs([a, b], blocked={("pos", "1")})) == []


def test_jaro_winkler_bounds():
    assert jaro_winkler("abc", "abc") == 1.0
    assert jaro_winkler("abc", "xyz") == 0.0


def test_rule_validation_errors():
    bad = [None, [], [{"field": "visits_12m"}], [{"field": "colour", "op": "=", "value": "red"}],
           [{"field": "visits_12m", "op": "~", "value": 1}],
           [{"field": "visits_12m", "op": ">", "value": "many"}],
           [{"field": "consent.bogus", "op": "=", "value": True}],
           [{"field": "consent.analytics", "op": "=", "value": "yes"}]]
    for rules in bad:
        with pytest.raises(UnprocessableError):
            validate_rules(rules)


def test_rule_matching_and_eligibility():
    rules = validate_rules([{"field": "favourite_category", "op": "=", "value": "Apparel"},
                            {"field": "total_spend_12m", "op": ">=", "value": 10000},
                            {"field": "consent.marketing_email", "op": "=", "value": True}])
    p = SimpleNamespace(favourite_category="Apparel", total_spend_12m=12200.0)
    assert rule_matches(p, {"marketing_email": True}, rules)
    assert not rule_matches(p, {"marketing_email": False}, rules)
    assert marketing_eligible("25-34") and not marketing_eligible("<18") and not marketing_eligible(None)
