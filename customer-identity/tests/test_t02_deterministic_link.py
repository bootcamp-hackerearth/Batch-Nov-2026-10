"""Acceptance Test T-02: Deterministic Link (F-02, R-02).

Scenario: Two records share the same verified email but have different names.
Input:    POS record ('Ananya Rao', 'a@shop.in', verified=True)
          E-com record ('A R', 'a@shop.in', verified=True)
Expected: Merged into 1 golden profile with match_rule = 'email' and score = 1.0.
"""

from matching.deterministic import DeterministicMatcher
from models import SourceRecord


def test_t02_deterministic_verified_email_link() -> None:
    records = [
        SourceRecord("pos", "P1", email_norm="a@shop.in", email_verified=True, name_norm="Ananya Rao"),
        SourceRecord("ecom", "E1", email_norm="a@shop.in", email_verified=True, name_norm="A R"),
    ]
    profiles, links = DeterministicMatcher().resolve_all(records)

    assert len(profiles) == 1
    assert all(link.match_rule == "email" and link.score == 1.0 for link in links)
