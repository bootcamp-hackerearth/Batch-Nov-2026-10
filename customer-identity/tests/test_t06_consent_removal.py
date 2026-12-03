"""Acceptance Test T-06: Consent Removal Within 24 Hours (F-06, R-04).

Scenario: Customer in an active email marketing segment withdraws marketing_email consent.
Input:    Set marketing_email = False.
Expected: Customer is removed from the segment within 24 hours in the test clock.
"""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from consent.consent import ConsentManager
from models import GoldenProfile, Segment
from segments.refresh import refresh_segment


def test_t06_consent_withdrawal_removes_within_24h() -> None:
    gid = str(uuid4())
    profile = GoldenProfile(
        golden_id=gid,
        name="Meera",
        total_spend_12m=15000,
        favourite_category="Apparel",
    )
    segment = Segment(
        name="Email VIPs",
        rule_json={
            "logic": "AND",
            "conditions": [{"field": "consent.marketing_email", "op": "=", "value": True}],
        },
        owner="analyst",
    )

    cm = ConsentManager()
    t0 = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)
    cm.record_change(gid, "marketing_email", True, "web", changed_at=t0)

    _, members_before = refresh_segment(
        segment, [profile], {gid: cm.get_latest_flags(gid, as_of=t0)}
    )
    assert gid in members_before

    withdraw_time = t0 + timedelta(hours=2)
    cm.record_change(gid, "marketing_email", False, "app", changed_at=withdraw_time)
    check_time = withdraw_time + timedelta(hours=12)

    updated = cm.propagate_withdrawals(
        {segment.segment_id: members_before},
        {segment.segment_id: "email"},
        test_clock=check_time,
    )

    assert cm.effective_within_24h(withdraw_time, check_time)
    assert gid not in updated[segment.segment_id]
