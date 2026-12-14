from matching.deterministic import deterministic_rule, find_links, group_records
from models import SourceRecord


def test_t02_same_verified_email_different_names():
    a = SourceRecord("pos", "P1", email_norm="x@y.com", email_verified=True, name_norm="ASHA NAIR")
    b = SourceRecord("ecom", "E1", email_norm="x@y.com", email_verified=True, name_norm="RAVI KUMAR")
    assert deterministic_rule(a, b) == "email"
    assert len(group_records([a, b])) == 1


def test_email_needs_both_verified():
    a = SourceRecord("pos", "P1", email_norm="x@y.com", email_verified=True)
    b = SourceRecord("ecom", "E1", email_norm="x@y.com", email_verified=False)
    assert deterministic_rule(a, b) is None


def test_same_mobile_matches():
    a = SourceRecord("loyalty", "L1", mobile_norm="+919876543210")
    b = SourceRecord("pos", "P2", mobile_norm="+919876543210")
    assert deterministic_rule(a, b) == "mobile"


def test_missing_mobiles_never_match():
    a = SourceRecord("pos", "P1")
    b = SourceRecord("ecom", "E1")
    assert deterministic_rule(a, b) is None


def test_find_links_returns_expected_pairs():
    a = SourceRecord("pos", "P1", email_norm="x@y.com", email_verified=True)
    b = SourceRecord("ecom", "E1", email_norm="x@y.com", email_verified=True)
    c = SourceRecord("loyalty", "L1", mobile_norm="+919876543210")
    d = SourceRecord("pos", "P2", mobile_norm="+919876543210")
    links = find_links([a, b, c, d])
    assert [(x.key, y.key, rule) for x, y, rule in links] == [
        (("pos", "P1"), ("ecom", "E1"), "email"),
        (("loyalty", "L1"), ("pos", "P2"), "mobile"),
    ]


def test_group_records_chains_matches():
    a = SourceRecord("pos", "P1", email_norm="x@y.com", email_verified=True)
    b = SourceRecord("ecom", "E1", email_norm="x@y.com", email_verified=True,
                     mobile_norm="+919876543210")
    c = SourceRecord("loyalty", "L1", mobile_norm="+919876543210")
    groups = group_records([a, b, c])
    assert len(groups) == 1
    assert len(groups[0]) == 3


def test_group_records_keeps_unrelated_records_apart():
    a = SourceRecord("pos", "P1", mobile_norm="+919111111111")
    b = SourceRecord("ecom", "E1", mobile_norm="+919222222222")
    assert len(group_records([a, b])) == 2