"""Business Rule R-05: Sensitive Attributes Rejected in Segment Rules (F-07, R-05).

Scenario: Segment rule builder receives a forbidden sensitive attribute.
Input:    Rule referencing 'religion' (or health, precise_location, dob, date_of_birth).
Expected: Rejected with SensitiveAttributeError.
"""

import pytest

from segments.rules import SensitiveAttributeError, SegmentRule


@pytest.mark.parametrize("field_name", ["health", "religion", "precise_location", "dob", "date_of_birth"])
def test_r05_sensitive_attribute_rejected(field_name: str) -> None:
    with pytest.raises(SensitiveAttributeError):
        SegmentRule(
            {
                "logic": "AND",
                "conditions": [{"field": field_name, "op": "=", "value": "X"}],
            }
        )
