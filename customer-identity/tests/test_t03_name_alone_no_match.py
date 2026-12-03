"""Acceptance Test T-03: Name Alone Does Not Match (F-02, R-02).

Scenario: Two records have the exact same name, but different mobile and email.
Input:    POS ('Kiran Patel', '+919800000001', 'k1@shop.in')
          E-com ('Kiran Patel', '+919800000002', 'k2@shop.in')
Expected: Kept separate as 2 golden profiles.
"""

from matching.deterministic import DeterministicMatcher
from models import SourceRecord


def test_t03_name_alone_does_not_match() -> None:
    records = [
        SourceRecord(
            "pos",
            "P1",
            mobile_norm="+919800000001",
            email_norm="k1@shop.in",
            email_verified=True,
            name_norm="Kiran Patel",
        ),
        SourceRecord(
            "ecom",
            "E1",
            mobile_norm="+919800000002",
            email_norm="k2@shop.in",
            email_verified=True,
            name_norm="Kiran Patel",
        ),
    ]
    profiles, _ = DeterministicMatcher().resolve_all(records)

    assert len(profiles) == 2
