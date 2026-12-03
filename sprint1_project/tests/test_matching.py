import pytest

from core.exceptions import ValidationError
from core.ingest import EcommerceAdapter, PosAdapter
from core.matching import (DeterministicMatcher, Decision, MatchEngine, MatchResult,
                           ProbabilisticMatcher, jaro_winkler)
from core.normalise import Normaliser

pos, ecom, engine = PosAdapter(), EcommerceAdapter(), MatchEngine()


def make_pos(sid, **kw):
    return pos.to_record({"id": sid, "name": "Priya Sharma", "postcode": "641001", **kw})


def make_ecom(sid, **kw):
    return ecom.to_record({"account_id": sid, "name": "Priya Sharma", "postcode": "641001", **kw})


def test_mobile_normalised_to_e164():
    assert Normaliser.mobile("98765 43210") == "+919876543210"
    assert Normaliser.mobile("+91 98765-43210") == "+919876543210"
    assert Normaliser.mobile("123") is None


def test_same_mobile_is_deterministic_match():
    a = make_pos("1", mobile="9876543210")
    b = make_ecom("2", phone="+919876543210", name="Someone Else")
    assert DeterministicMatcher().match(a, b) == MatchResult(1.0, "mobile")


def test_email_needs_both_verified():
    a = make_pos("1", email="a@x.com")                       # POS emails are never verified
    b = make_ecom("2", email="a@x.com", email_verified=True)
    assert DeterministicMatcher().match(a, b) is None
    a.email_verified = True
    assert DeterministicMatcher().match(a, b).rule == "verified_email"


def test_never_match_on_name_alone():
    a = make_pos("1", postcode="111111")
    b = make_ecom("2", postcode="222222")
    assert engine.evaluate(a, b) is None


def test_probabilistic_review_band():
    a = make_pos("1", email="priya@x.com")
    b = make_ecom("2", email="p@y.com")
    result = engine.evaluate(a, b)
    assert result.rule == "probabilistic" and 0.70 <= result.score < 0.90
    assert engine.decide(result) is Decision.REVIEW


def test_probabilistic_auto_band():
    a = make_pos("1", email="priya@x.com")
    b = make_ecom("2", email="priya@y.com")
    assert engine.decide(engine.evaluate(a, b)) is Decision.AUTO


def test_candidate_pairs_is_a_generator_and_respects_blocked():
    a, b = make_pos("1", mobile="9876543210"), make_ecom("2", phone="9876543210")
    assert len(list(engine.candidate_pairs([a, b]))) == 1
    assert list(engine.candidate_pairs([a, b], blocked={a.key})) == []


def test_polymorphism_custom_matcher_in_engine():
    class AlwaysMatch(ProbabilisticMatcher):
        def match(self, a, b):
            return MatchResult(0.95, "probabilistic")
    custom = MatchEngine([AlwaysMatch()])
    assert custom.decide(custom.evaluate(make_pos("1"), make_ecom("2"))) is Decision.AUTO


def test_jaro_winkler_bounds():
    assert jaro_winkler("abc", "abc") == 1.0
    assert jaro_winkler("abc", "xyz") == 0.0


def test_adapter_rejects_row_without_id():
    with pytest.raises(ValidationError):
        pos.to_record({"name": "No Id"})
