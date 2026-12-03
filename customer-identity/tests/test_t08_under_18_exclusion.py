"""Acceptance Test T-08: Under-18 Exclusion (R-07).

Scenario: A customer profile with age band under 18 matches segment spend/category rules.
Input:    Profile with age_band = 'under_18'.
Expected: Profile is excluded from segment membership.
"""

from models import GoldenProfile, Segment
from segments.refresh import refresh_segment


def test_t08_under_18_excluded_from_segment() -> None:
    minor = GoldenProfile(
        golden_id="gid-minor",
        name="Teen",
        total_spend_12m=20000,
        favourite_category="Apparel",
    )
    segment = Segment(
        name="Apparel Buyers",
        rule_json={
            "logic": "AND",
            "conditions": [{"field": "favourite_category", "op": "=", "value": "Apparel"}],
        },
        owner="analyst",
    )

    _, members = refresh_segment(
        segment,
        [minor],
        {"gid-minor": {"marketing_email": True}},
        age_bands={"gid-minor": "under_18"},
    )

    assert "gid-minor" not in members
