from datetime import datetime, timezone
from uuid import uuid4

import pytest

from consent.consent import current_consent, has_consent, record_consent_change
from models import Segment
from segments.refresh import (IST, is_refresh_due, last_scheduled_refresh,
                              next_scheduled_refresh, refresh_due_segments,
                              refresh_segment, remove_withdrawn, to_ist, within_24_hours)

NOV1 = datetime(2026, 11, 1)


# ---- F-06 consent ----
def test_record_consent_change_keeps_history():
    history, gid = [], uuid4()
    record_consent_change(history, gid, "marketing_email", True, "web", NOV1)
    record_consent_change(history, gid, "marketing_email", False, "app", datetime(2026, 12, 1))
    assert len(history) == 2


def test_record_consent_change_rejects_bad_purpose_and_source():
    history, gid = [], uuid4()
    with pytest.raises(ValueError):
        record_consent_change(history, gid, "marketing_fax", True, "web", NOV1)
    with pytest.raises(ValueError):
        record_consent_change(history, gid, "analytics", True, "fax", NOV1)
    assert history == []


def test_current_consent_defaults_to_false():
    flags = current_consent([], uuid4())
    assert flags == {"analytics": False, "marketing_email": False,
                     "marketing_sms": False, "marketing_whatsapp": False}


def test_current_consent_latest_change_wins():
    history, gid = [], uuid4()
    record_consent_change(history, gid, "marketing_email", True, "web", NOV1)
    record_consent_change(history, gid, "marketing_sms", True, "store", NOV1)
    record_consent_change(history, gid, "marketing_email", False, "app", datetime(2026, 12, 1))
    assert has_consent(history, gid, "marketing_email") is False
    assert has_consent(history, gid, "marketing_sms") is True
    # entered later, but dated earlier: must not override the newer change
    record_consent_change(history, gid, "marketing_email", True, "web", datetime(2026, 10, 1))
    assert has_consent(history, gid, "marketing_email") is False


def test_other_customer_has_no_consent():
    history = []
    record_consent_change(history, uuid4(), "marketing_email", True, "web", NOV1)
    assert has_consent(history, uuid4(), "marketing_email") is False


def test_has_consent_unknown_purpose():
    with pytest.raises(ValueError):
        has_consent([], uuid4(), "marketing_fax")


# ---- F-08 schedule ----
def test_to_ist():
    naive = to_ist(datetime(2026, 12, 2, 10, 0))
    assert naive.utcoffset() == IST.utcoffset(None)
    assert naive.hour == 10
    converted = to_ist(datetime(2026, 12, 2, 0, 0, tzinfo=timezone.utc))
    assert (converted.hour, converted.minute) == (5, 30)


@pytest.mark.parametrize("now_value, expected", [
    (datetime(2026, 12, 2, 10, 0), datetime(2026, 12, 2, 3, 0, tzinfo=IST)),
    (datetime(2026, 12, 2, 2, 0), datetime(2026, 12, 1, 3, 0, tzinfo=IST)),
    (datetime(2026, 12, 2, 3, 0), datetime(2026, 12, 2, 3, 0, tzinfo=IST)),
])
def test_last_scheduled_refresh(now_value, expected):
    assert last_scheduled_refresh(now_value) == expected


def test_next_scheduled_refresh():
    assert next_scheduled_refresh(datetime(2026, 12, 2, 10, 0)) == datetime(2026, 12, 3, 3, 0, tzinfo=IST)


def test_is_refresh_due(big_spender_rule):
    seg = Segment(uuid4(), "Big", big_spender_rule, "analyst", datetime(2026, 12, 1, 3, 30), 2)
    assert is_refresh_due(seg, datetime(2026, 12, 2, 10, 0)) is True
    assert is_refresh_due(seg, datetime(2026, 12, 2, 2, 0)) is False


def test_refresh_due_segments_skips_fresh_ones(big_spender_rule, make_profile):
    p = make_profile()
    history = []
    record_consent_change(history, p.golden_id, "marketing_email", True, "web", NOV1)
    due = Segment(uuid4(), "Due", big_spender_rule, "analyst", datetime(2026, 12, 1, 3, 30), 0)
    fresh = Segment(uuid4(), "Fresh", big_spender_rule, "analyst", datetime(2026, 12, 2, 5, 0), 0)
    results = refresh_due_segments([due, fresh], [p], history, datetime(2026, 12, 2, 10, 0))
    assert len(results) == 1
    assert results[0].segment.name == "Due"
    assert results[0].segment.member_count == 1


# ---- T-06 / R-04 ----
def test_t06_consent_removal(big_spender_rule, make_profile):
    p1, p2 = make_profile("ASHA NAIR"), make_profile("RAVI KUMAR")
    history = []
    for p in (p1, p2):
        record_consent_change(history, p.golden_id, "marketing_email", True, "web", NOV1)
    seg = Segment(uuid4(), "Big", big_spender_rule, "analyst", datetime(2026, 12, 1, 3, 30), 2)
    memberships = {seg.segment_id: [p1.golden_id, p2.golden_id]}

    change = record_consent_change(history, p2.golden_id, "marketing_email", False, "app",
                                   datetime(2026, 12, 2, 10, 0))

    # event-driven removal
    assert remove_withdrawn(memberships, change) == 1
    assert p2.golden_id not in memberships[seg.segment_id]
    assert within_24_hours(change.changed_at, datetime(2026, 12, 2, 10, 5)) is True
    assert within_24_hours(change.changed_at, datetime(2026, 12, 3, 10, 1)) is False

    # nightly refresh also leaves them out, still inside 24 hours
    result = refresh_segment(seg, [p1, p2], history, datetime(2026, 12, 3, 3, 0))
    assert result.segment.member_count == 1
    assert p2.golden_id not in result.member_ids
    assert within_24_hours(change.changed_at, datetime(2026, 12, 3, 3, 0)) is True


def test_remove_withdrawn_ignores_grants_and_non_marketing(make_profile):
    p = make_profile()
    history = []
    grant = record_consent_change(history, p.golden_id, "marketing_email", True, "web", NOV1)
    analytics_off = record_consent_change(history, p.golden_id, "analytics", False, "web", NOV1)
    memberships = {uuid4(): [p.golden_id]}
    assert remove_withdrawn(memberships, grant) == 0
    assert remove_withdrawn(memberships, analytics_off) == 0
    assert list(memberships.values())[0] == [p.golden_id]