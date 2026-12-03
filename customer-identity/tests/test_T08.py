from datetime import date, datetime
from uuid import uuid4

import pytest

from consent.consent import age_on, is_old_enough, record_consent_change
from models import Segment
from segments.refresh import refresh_segment
from segments.rules import build_segment

TODAY = date(2026, 12, 2)


@pytest.mark.parametrize("dob, expected", [
    (date(2012, 5, 1), 14),
    (date(2008, 12, 2), 18),      # 18th birthday is today
    (date(2008, 12, 3), 17),      # 18th birthday is tomorrow
])
def test_age_on(dob, expected):
    assert age_on(dob, TODAY) == expected


def test_is_old_enough():
    child, adult = uuid4(), uuid4()
    birth = {child: date(2012, 5, 1), adult: date(1990, 1, 1)}
    assert is_old_enough(child, birth, TODAY) is False
    assert is_old_enough(adult, birth, TODAY) is True
    assert is_old_enough(uuid4(), birth, TODAY) is True        # unknown age is not excluded


@pytest.fixture
def child_and_adult(make_profile):
    child, adult = make_profile("ASHA NAIR"), make_profile("ANU THOMAS")
    history = []
    for p in (child, adult):
        record_consent_change(history, p.golden_id, "marketing_email", True, "web", datetime(2026, 11, 1))
    birth = {child.golden_id: date(2012, 5, 1), adult.golden_id: date(1990, 1, 1)}
    return child, adult, history, birth


def test_t08_build_segment_excludes_under_18(child_and_adult, big_spender_rule, now):
    child, adult, history, birth = child_and_adult
    everyone = build_segment("Big", big_spender_rule, "analyst", [child, adult], history, now)
    assert everyone.segment.member_count == 2
    adults_only = build_segment("Big", big_spender_rule, "analyst", [child, adult], history, now, birth)
    assert adults_only.member_ids == [adult.golden_id]


def test_t08_refresh_excludes_under_18(child_and_adult, big_spender_rule):
    child, adult, history, birth = child_and_adult
    seg = Segment(uuid4(), "Big", big_spender_rule, "analyst", datetime(2026, 12, 1, 3, 30), 2)
    result = refresh_segment(seg, [child, adult], history, datetime(2026, 12, 3, 3, 0), birth)
    assert result.segment.member_count == 1
    assert child.golden_id not in result.member_ids