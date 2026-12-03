"""Acceptance Test T-01: Mobile Normalisation (F-01, R-01).

Scenario: Indian mobile number with leading 0 and spaces.
Input:    '098765 43210'
Expected: Stored in E.164 format as '+919876543210'.
"""

import pytest

from ingest.normalise import normalise_mobile


def test_t01_mobile_normalisation() -> None:
    raw_mobile = "098765 43210"
    result = normalise_mobile(raw_mobile)
    assert result == "+919876543210"


def test_t01_rejects_fewer_than_10_digits() -> None:
    with pytest.raises(ValueError):
        normalise_mobile("98765")
