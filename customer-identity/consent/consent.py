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
    if ages and golden_id in ages and ages[golden_id] < MIN_MARKETING_AGE:
        return True
    if age_bands and golden_id in age_bands:
        return age_bands[golden_id].strip().lower() in UNDER_18_BANDS
    return False


class ConsentManager:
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
        entry = Consent(
            golden_id=golden_id,
            purpose=purpose,
            granted=granted,
            source=source,
            changed_at=changed_at or datetime.now(timezone.utc),
        )
        self._history.setdefault(entry.golden_id, []).append(entry)
        return entry

    def get_latest_flags(self, golden_id: str, as_of: datetime | None = None) -> dict[str, bool]:
        events = self._history.get(golden_id, [])
        if as_of is not None:
            events = [e for e in events if e.changed_at <= as_of]
        return {c.purpose: c.granted for c in sorted(events, key=lambda c: c.changed_at)}

    def is_marketing_allowed(
        self,
        golden_id: str,
        channel: str,
        as_of: datetime | None = None,
        age_bands: dict[str, str] | None = None,
        ages: dict[str, int] | None = None,
    ) -> bool:
        if is_under_18(golden_id, age_bands=age_bands, ages=ages):
            return False
        purpose = CHANNEL_TO_PURPOSE.get(channel.strip().lower())
        if not purpose:
            raise ValueError(f"Unknown marketing channel/purpose: {channel}")
        return self.get_latest_flags(golden_id, as_of=as_of).get(purpose, False)

    def propagate_withdrawals(
        self,
        segment_members: dict[str, set[str]],
        segment_channels: dict[str, str],
        test_clock: datetime | None = None,
        age_bands: dict[str, str] | None = None,
        ages: dict[str, int] | None = None,
    ) -> dict[str, set[str]]:
        now = test_clock or datetime.now(timezone.utc)
        return {
            seg_id: {
                gid
                for gid in members
                if self.is_marketing_allowed(
                    gid,
                    channel=segment_channels.get(seg_id, "marketing_email"),
                    as_of=now,
                    age_bands=age_bands,
                    ages=ages,
                )
            }
            for seg_id, members in segment_members.items()
        }

    def effective_within_24h(self, changed_at: datetime, check_at: datetime) -> bool:
        return timedelta(0) <= (check_at - changed_at) <= timedelta(hours=24)
