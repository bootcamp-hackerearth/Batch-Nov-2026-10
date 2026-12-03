from datetime import date, datetime
from decimal import Decimal

import pytest

from golden.merge import merge_records
from golden.recalc import Sale, pick_email, pick_mobile, pick_name, recalculate_golden
from golden.unmerge import unmerge_record
from models import SourceRecord


# ---- picking the best values ----
def test_pick_mobile_takes_most_recent():
    old = SourceRecord("pos", "P1", mobile_norm="+919111111111", loaded_at=datetime(2025, 1, 1))
    new = SourceRecord("ecom", "E1", mobile_norm="+919222222222", loaded_at=datetime(2026, 1, 1))
    assert pick_mobile([old, new]) == "+919222222222"
    assert pick_mobile([SourceRecord("pos", "P2")]) is None


def test_pick_email_prefers_verified_then_latest():
    verified_old = SourceRecord("pos", "P1", email_norm="v@b.com", email_verified=True,
                                loaded_at=datetime(2025, 1, 1))
    unverified_new = SourceRecord("ecom", "E1", email_norm="u@b.com", loaded_at=datetime(2026, 1, 1))
    assert pick_email([verified_old, unverified_new]) == "v@b.com"
    assert pick_email([unverified_new]) == "u@b.com"
    assert pick_email([SourceRecord("pos", "P2")]) is None


def test_pick_name_most_frequent_then_most_recent():
    a = SourceRecord("pos", "P1", name_norm="ASHA NAIR", loaded_at=datetime(2025, 1, 1))
    b = SourceRecord("ecom", "E1", name_norm="ASHA NAIR", loaded_at=datetime(2025, 6, 1))
    c = SourceRecord("loyalty", "L1", name_norm="ASHA NAYAR", loaded_at=datetime(2026, 1, 1))
    assert pick_name([a, b, c]) == "ASHA NAIR"                 # 2 against 1
    assert pick_name([a, c]) == "ASHA NAYAR"                   # tie: most recent wins
    assert pick_name([SourceRecord("pos", "P2")]) == ""


# ---- F-05 ----
@pytest.fixture
def trio():
    a = SourceRecord("pos", "P1", mobile_norm="+919876543210", email_norm="old@b.com",
                     name_norm="ASHA NAIR", loaded_at=datetime(2025, 3, 1))
    b = SourceRecord("ecom", "E1", mobile_norm="+919876500000", email_norm="asha@b.com",
                     email_verified=True, name_norm="ASHA NAIR", loaded_at=datetime(2026, 6, 1))
    c = SourceRecord("loyalty", "L1", name_norm="ASHA NAYAR", loaded_at=datetime(2026, 10, 1))
    return a, b, c


def test_recalculate_golden(trio, now):
    sales = [
        Sale("pos", "P1", "Apparel", Decimal("8000"), datetime(2026, 5, 1)),
        Sale("ecom", "E1", "Apparel", Decimal("3000"), datetime(2026, 9, 1)),
        Sale("ecom", "E1", "Grocery", Decimal("1500"), datetime(2026, 10, 1)),
        Sale("pos", "P1", "Grocery", Decimal("9000"), datetime(2025, 1, 1)),    # too old
        Sale("pos", "OTHER", "Apparel", Decimal("999"), datetime(2026, 10, 1)),  # not linked
    ]
    from uuid import uuid4
    p = recalculate_golden(uuid4(), list(trio), sales, now)
    assert p.mobile == "+919876500000"
    assert p.email == "asha@b.com"
    assert p.name == "ASHA NAIR"
    assert p.first_seen == date(2025, 3, 1)
    assert p.last_seen == date(2026, 10, 1)
    assert p.total_spend_12m == Decimal("12500.00")
    assert p.visits_12m == 3
    assert p.favourite_category == "Apparel"


def test_recalculate_golden_without_sales(trio, now):
    from uuid import uuid4
    p = recalculate_golden(uuid4(), list(trio), [], now)
    assert p.total_spend_12m == Decimal("0.00")
    assert p.favourite_category == "Unknown"


def test_recalculate_golden_needs_records(now):
    from uuid import uuid4
    with pytest.raises(ValueError):
        recalculate_golden(uuid4(), [], [], now)


# ---- F-04 merge and unmerge (T-05) ----
@pytest.fixture
def merge_setup():
    a = SourceRecord("pos", "P1", mobile_norm="+919876543210", email_norm="a@b.com",
                     email_verified=True, name_norm="ASHA NAIR", loaded_at=datetime(2025, 3, 1))
    b = SourceRecord("ecom", "E1", mobile_norm="+919876543210", name_norm="ASHA NAIR",
                     loaded_at=datetime(2026, 6, 1))
    c = SourceRecord("loyalty", "L1", mobile_norm="+919876543210", name_norm="ASHA NAYAR",
                     loaded_at=datetime(2026, 10, 1))
    sales = [Sale("pos", "P1", "Apparel", Decimal("8000"), datetime(2026, 5, 1)),
             Sale("ecom", "E1", "Grocery", Decimal("1500"), datetime(2026, 9, 1)),
             Sale("loyalty", "L1", "Footwear", Decimal("700"), datetime(2026, 10, 5))]
    return a, b, c, sales


def test_merge_records(merge_setup, now):
    a, b, c, sales = merge_setup
    merged = merge_records([a, b, c], "mobile", 1.0, sales, now)
    assert len(merged.links) == 3
    assert {l.golden_id for l in merged.links} == {merged.profile.golden_id}
    assert all(l.match_rule == "mobile" for l in merged.links)
    assert merged.audit.action == "merge"
    assert len(merged.audit.source_refs) == 3
    assert merged.profile.total_spend_12m == Decimal("10200.00")
    assert merged.profile.favourite_category == "Apparel"


def test_merge_needs_two_different_records(merge_setup, now):
    a, b, c, sales = merge_setup
    with pytest.raises(ValueError):
        merge_records([a], "mobile", 1.0, sales, now)
    with pytest.raises(ValueError):
        merge_records([a, a], "mobile", 1.0, sales, now)


def test_t05_unmerge(merge_setup, now):
    a, b, c, sales = merge_setup
    merged = merge_records([a, b, c], "mobile", 1.0, sales, now)
    res = unmerge_record(merged.profile.golden_id, [a, b, c], merged.links,
                         "loyalty", "L1", sales, now, "user42")

    assert res.original_profile.golden_id != res.new_profile.golden_id
    assert res.original_profile.total_spend_12m == Decimal("9500.00")
    assert res.original_profile.name == "ASHA NAIR"
    assert res.new_profile.total_spend_12m == Decimal("700.00")
    assert res.new_profile.name == "ASHA NAYAR"
    assert res.new_profile.favourite_category == "Footwear"
    assert len(res.remaining_links) == 2
    assert res.new_link.match_rule == "manual"
    assert res.audit.action == "unmerge"
    assert res.audit.source_refs == [{"source_system": "loyalty", "source_id": "L1"}]


def test_unmerge_unknown_record(merge_setup, now):
    a, b, c, sales = merge_setup
    merged = merge_records([a, b, c], "mobile", 1.0, sales, now)
    with pytest.raises(LookupError):
        unmerge_record(merged.profile.golden_id, [a, b, c], merged.links,
                       "pos", "ZZZ", sales, now, "user42")


def test_unmerge_only_link_is_rejected(merge_setup, now):
    a, b, c, sales = merge_setup
    merged = merge_records([a, b, c], "mobile", 1.0, sales, now)
    res = unmerge_record(merged.profile.golden_id, [a, b, c], merged.links,
                         "loyalty", "L1", sales, now, "user42")
    with pytest.raises(ValueError, match="only link"):
        unmerge_record(res.new_profile.golden_id, [c], [res.new_link],
                       "loyalty", "L1", sales, now, "user42")