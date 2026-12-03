from datetime import datetime, timedelta
from uuid import uuid4

import pytest

from matching.probabilistic import (auto_close_stale, classify_score, cosine_similarity,
                                    decide_review, find_probable_matches, score_match)
from models import ReviewItem, SourceRecord


@pytest.mark.parametrize("score, expected", [
    (0.92, "merge"), (0.90, "merge"),
    (0.89, "review"), (0.80, "review"), (0.70, "review"),
    (0.69, "no_match"), (0.60, "no_match"),
])
def test_t04_classify_score(score, expected):
    assert classify_score(score) == expected


def test_cosine_similarity():
    assert cosine_similarity({"A": 1, "B": 2}, {"A": 1, "B": 2}) == pytest.approx(1.0)
    assert cosine_similarity({"A": 1}, {"B": 1}) == 0.0
    assert cosine_similarity({}, {"A": 1}) == 0.0
    assert cosine_similarity({"A": 0}, {"A": 1}) == 0.0


def test_score_match_deterministic_email():
    a = SourceRecord("pos", "P1", email_norm="a@b.com", email_verified=True)
    b = SourceRecord("ecom", "E1", email_norm="a@b.com", email_verified=True)
    result = score_match(a, b)
    assert (result.decision, result.match_rule, result.score) == ("merge", "email", 1.0)


def test_score_match_typo_in_name_merges():
    e = SourceRecord("pos", "P3", name_norm="ASHA NAIR", postcode="670101")
    f = SourceRecord("ecom", "E3", name_norm="ASHA NAIRR", postcode="670101")
    result = score_match(e, f, "12 MG Road", "12 mg road",
                         {"Apparel": 500, "Grocery": 200}, {"Apparel": 450, "Grocery": 250})
    assert result.decision == "merge"
    assert result.match_rule == "probabilistic"
    assert result.score >= 0.90


def test_score_match_different_postcode_is_no_match():
    e = SourceRecord("pos", "P3", name_norm="ASHA NAIR", postcode="670101")
    f = SourceRecord("ecom", "E3", name_norm="ASHA NAIR", postcode="670102")
    assert score_match(e, f).decision == "no_match"


def test_score_match_missing_postcode_is_no_match():
    e = SourceRecord("pos", "P3", name_norm="ASHA NAIR")
    f = SourceRecord("ecom", "E3", name_norm="ASHA NAIR")
    assert score_match(e, f).decision == "no_match"


def test_score_match_low_name_similarity_is_no_match():
    e = SourceRecord("pos", "P3", name_norm="ASHA NAIR", postcode="670101")
    f = SourceRecord("ecom", "E3", name_norm="RAVI KUMAR", postcode="670101")
    assert score_match(e, f).decision == "no_match"


def test_find_probable_matches_splits_merge_and_review(now):
    r1 = SourceRecord("pos", "P1", name_norm="ASHA NAIR", postcode="670101")
    r2 = SourceRecord("ecom", "E1", name_norm="ASHA NAIRR", postcode="670101")
    r3 = SourceRecord("pos", "P2", name_norm="RAVI KUMAR", postcode="670102")
    r4 = SourceRecord("ecom", "E2", name_norm="RAVI KUMARR", postcode="670102")
    r5 = SourceRecord("pos", "P3", name_norm="MEERA JOSE", postcode="670103")
    r6 = SourceRecord("ecom", "E3", name_norm="MEERA JOSEE", postcode="670103")
    addresses = {("pos", "P1"): "12 MG Road", ("ecom", "E1"): "12 mg road",
                 ("pos", "P2"): "5 Beach Road", ("ecom", "E2"): "5 beach road",
                 ("pos", "P3"): "7 Hill Street", ("ecom", "E3"): "99 Lake View"}
    spends = {("pos", "P1"): {"Apparel": 500, "Grocery": 200},
              ("ecom", "E1"): {"Apparel": 450, "Grocery": 250}}

    to_merge, to_review = find_probable_matches([r1, r2, r3, r4, r5, r6], now, addresses, spends)

    assert len(to_merge) == 1
    assert to_merge[0][2].score == pytest.approx(0.988, abs=0.001)
    assert len(to_review) == 1
    assert to_review[0].record_a == ("pos", "P2")
    assert float(to_review[0].score) == pytest.approx(0.791, abs=0.001)
    assert to_review[0].status == "open"


def test_find_probable_matches_leaves_deterministic_matches_to_f02(now):
    x = SourceRecord("pos", "P1", mobile_norm="+919876543210", name_norm="ASHA NAIR", postcode="670101")
    y = SourceRecord("ecom", "E1", mobile_norm="+919876543210", name_norm="ASHA NAIR", postcode="670101")
    assert find_probable_matches([x, y], now) == ([], [])


def make_item(created_at):
    return ReviewItem(uuid4(), ("pos", "P1"), ("ecom", "E1"), 0.75, created_at)


@pytest.mark.parametrize("decision, status", [("merge", "merged"), ("keep_separate", "kept_separate")])
def test_decide_review(now, decision, status):
    item = decide_review(make_item(now), decision, "reviewer1", now)
    assert item.status == status
    assert item.decided_by == "reviewer1"
    assert item.decided_at == now


def test_decide_review_twice_is_rejected(now):
    item = make_item(now)
    decide_review(item, "merge", "reviewer1", now)
    with pytest.raises(ValueError, match="already decided"):
        decide_review(item, "keep_separate", "reviewer2", now)


def test_decide_review_bad_decision(now):
    with pytest.raises(ValueError):
        decide_review(make_item(now), "maybe", "reviewer1", now)


def test_auto_close_stale(now):
    old = make_item(datetime(2026, 10, 1))
    exactly_30 = make_item(now - timedelta(days=30))
    fresh = make_item(datetime(2026, 11, 20))
    decided = make_item(datetime(2026, 10, 1))
    decide_review(decided, "merge", "reviewer1", now)

    assert auto_close_stale([old, exactly_30, fresh, decided], now) == 2
    assert old.status == "auto_closed"
    assert old.decided_by == "system"
    assert exactly_30.status == "auto_closed"
    assert fresh.status == "open"
    assert decided.status == "merged"