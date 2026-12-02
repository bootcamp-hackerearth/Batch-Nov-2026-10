import csv
from dataclasses import dataclass
from typing import Dict, List
from uuid import UUID, uuid4

from consent.consent import has_consent
from models import Consent

CHANNELS = {"email", "sms", "whatsapp"}
EXPORT_COLUMNS = ["golden_id", "channel"]        # R-06: nothing else is exported

@dataclass
class ExportResult:
    export_id: UUID
    channel: str
    rows: List[Dict[str, str]]

    @property
    def count(self) -> int:
        return len(self.rows)


def export_segment(
    member_ids: List[UUID], channel: str, consent_history: List[Consent]
) -> ExportResult:
    if channel not in CHANNELS:
        raise ValueError(f"channel must be one of {sorted(CHANNELS)}")
    purpose = f"marketing_{channel}"
    allowed = [gid for gid in member_ids if has_consent(consent_history, gid, purpose)]
    if not allowed:
        raise ValueError("channel consent filter removes everyone")      # API: 422
    rows = [{"golden_id": str(gid), "channel": channel} for gid in allowed]
    return ExportResult(uuid4(), channel, rows)


def write_export_csv(result: ExportResult, path: str) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=EXPORT_COLUMNS)
        writer.writeheader()
        writer.writerows(result.rows)

