"""Acceptance Test T-07: Export Filter & PII-Free Payload (F-08, R-06).

Scenario: Segment has 100 members, 30 without marketing_email consent, exported for email.
Input:    100 member IDs (70 opted-in, 30 opted-out), channel='email'.
Expected: Export count = 70 and each row contains ONLY 'golden_id' and 'channel'.
"""

from segments.export import export_segment


def test_t07_export_filter_and_no_pii() -> None:
    member_ids = [f"gid-{i}" for i in range(100)]
    consents = {gid: {"marketing_email": idx >= 30} for idx, gid in enumerate(member_ids)}

    result = export_segment("seg-1", member_ids, "email", consents)

    assert result["count"] == 70
    assert all(set(row.keys()) == {"golden_id", "channel"} for row in result["records"])
