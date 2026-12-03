from matching.deterministic import deterministic_rule, group_records
from matching.probabilistic import score_match
from models import SourceRecord


def make_pair():
    x = SourceRecord("pos", "P9", mobile_norm="+919111111111", email_norm="m@n.com", name_norm="ASHA NAIR")
    y = SourceRecord("ecom", "E9", mobile_norm="+919222222222", email_norm="o@n.com", name_norm="ASHA NAIR")
    return x, y


def test_t03_same_name_is_not_a_deterministic_match():
    x, y = make_pair()
    assert deterministic_rule(x, y) is None
    assert len(group_records([x, y])) == 2


def test_same_name_alone_scores_no_match():
    x, y = make_pair()
    assert score_match(x, y).decision == "no_match"


def test_same_name_and_postcode_without_address_still_no_match():
    x = SourceRecord("pos", "P1", name_norm="ASHA NAIR", postcode="670101")
    y = SourceRecord("ecom", "E1", name_norm="ASHA NAIR", postcode="670101")
    result = score_match(x, y)          # score is only 0.5 (name alone)
    assert result.decision == "no_match"