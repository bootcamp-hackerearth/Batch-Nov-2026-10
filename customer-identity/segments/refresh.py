import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

_PROJECT_DIR = Path(__file__).resolve().parent.parent
if str(_PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(_PROJECT_DIR))

from models import GoldenProfile, Segment
from segments.rules import SegmentRule


def iter_matching_members(
    rule: SegmentRule,
    profiles: list[GoldenProfile],
    consents_by_profile: dict[str, dict[str, bool]],
    age_bands: dict[str, str] | None = None,
    ages: dict[str, int] | None = None,
) -> Iterator[str]:
    for profile in profiles:
        if rule.matches(profile, consents_by_profile.get(profile.golden_id, {}), age_bands=age_bands, ages=ages):
            yield profile.golden_id


def refresh_segment(
    segment: Segment,
    profiles: list[GoldenProfile],
    consents_by_profile: dict[str, dict[str, bool]],
    age_bands: dict[str, str] | None = None,
    ages: dict[str, int] | None = None,
    refreshed_at: datetime | None = None,
) -> tuple[Segment, set[str]]:
    rule = SegmentRule(segment.rule_json)
    members = set(iter_matching_members(rule, profiles, consents_by_profile, age_bands=age_bands, ages=ages))
    segment.member_count = len(members)
    segment.last_refreshed = refreshed_at or datetime.now(timezone.utc)
    return segment, members
