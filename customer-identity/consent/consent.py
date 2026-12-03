"""Consent & preference management (F-06, R-04, R-07, T-06) for RET-CP-04."""

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

_PROJECT_DIR = Path(__file__).resolve().parent.parent
if str(_PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(_PROJECT_DIR))

from config import MIN_MARKETING_AGE
from models import Consent

CHANNEL_TO_PURPOSE = {
    "email": "marketing_email",
    "sms": "marketing_sms",
    "whatsapp": "marketing_whatsapp",
    "marketing_email": "marketing_email",
    "marketing_sms": "marketing_sms",
    "marketing_whatsapp": "marketing_whatsapp",
    "analytics": "analytics",
}
UNDER_18_BANDS = {"under_18", "<18", "0-17", "minor"}


def is_under_18(
    golden_id: str,
    age_bands: dict[str, str] | None = None,
    ages: dict[str, int] | None = None,
) -> bool:
    """Return True if customer is under MIN_MARKETING_AGE (R-07, T-08)."""
    if ages and golden_id in ages and ages[golden_id] < MIN_MARKETING_AGE:
        return True
    if age_bands and golden_id in age_bands:
        if age_bands[golden_id].strip().lower() in UNDER_18_BANDS:
            return True
    return False


class ConsentManager:
    """Stores timestamped consent history and propagates withdrawals within 24h."""

    def __init__(self) -> None:
        self._history: dict[str, list[Consent]] = {}

    def record_change(
        self,
        golden_id: str,
        purpose: str,
        granted: bool,
        source: str,
        changed_at: datetime | None = None,
    ) -> Consent:
        """Record a consent grant or withdrawal with timestamp and source (F-06)."""
        entry = Consent(
            golden_id=golden_id,
            purpose=purpose,
            granted=granted,
            source=source,
            changed_at=changed_at or datetime.now(timezone.utc),
        )
        self._history.setdefault(entry.golden_id, []).append(entry)
        return entry

    def get_latest_flags(
        self, golden_id: str, as_of: datetime | None = None
    ) -> dict[str, bool]:
        """Return latest consent flag per purpose up to as_of."""
        events = self._history.get(golden_id, [])
        if as_of is not None:
            events = [e for e in events if e.changed_at <= as_of]
        ordered = sorted(events, key=lambda c: c.changed_at)
        return {c.purpose: c.granted for c in ordered}

    def is_marketing_allowed(
        self,
        golden_id: str,
        channel: str,
        as_of: datetime | None = None,
        age_bands: dict[str, str] | None = None,
        ages: dict[str, int] | None = None,
    ) -> bool:
        """Check consent flag AND minimum marketing age (R-04, R-07)."""
        if is_under_18(golden_id, age_bands=age_bands, ages=ages):
            return False
        purpose = CHANNEL_TO_PURPOSE.get(channel.strip().lower())
        if not purpose:
            raise ValueError(f"Unknown marketing channel/purpose: {channel}")
        flags = self.get_latest_flags(golden_id, as_of=as_of)
        return flags.get(purpose, False)

    def propagate_withdrawals(
        self,
        segment_members: dict[str, set[str]],
        segment_channels: dict[str, str],
        test_clock: datetime | None = None,
        age_bands: dict[str, str] | None = None,
        ages: dict[str, int] | None = None,
    ) -> dict[str, set[str]]:
        """Remove customers whose marketing consent was withdrawn (R-04, T-06)."""
        now = test_clock or datetime.now(timezone.utc)
        updated: dict[str, set[str]] = {}
        for seg_id, members in segment_members.items():
            channel = segment_channels.get(seg_id, "marketing_email")
            kept = {
                gid
                for gid in members
                if self.is_marketing_allowed(
                    gid, channel=channel, as_of=now, age_bands=age_bands, ages=ages
                )
            }
            updated[seg_id] = kept
        return updated

    def effective_within_24h(self, changed_at: datetime, check_at: datetime) -> bool:
        """Verify removal timestamp falls within the 24-hour SLA (R-04, T-06)."""
        return timedelta(0) <= (check_at - changed_at) <= timedelta(hours=24)