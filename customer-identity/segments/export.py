"""Consent-checked, PII-free segment export (F-08, R-06, T-07) using requests."""

import sys
from pathlib import Path
from typing import Any
from uuid import uuid4

import requests

_PROJECT_DIR = Path(__file__).resolve().parent.parent
if str(_PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(_PROJECT_DIR))

from consent.consent import CHANNEL_TO_PURPOSE, is_under_18


class EmptyExportError(ValueError):
    """Raised when consent/age filtering leaves zero exportable members (TDD 422)."""


def build_export_records(
    member_ids: set[str] | list[str],
    channel: str,
    consents_by_profile: dict[str, dict[str, bool]],
    age_bands: dict[str, str] | None = None,
    ages: dict[str, int] | None = None,
) -> list[dict[str, str]]:
    """Build export payload containing ONLY golden_id and channel (R-06, T-07)."""
    norm_channel = channel.strip().lower()
    if norm_channel not in {"email", "sms", "whatsapp"}:
        raise ValueError("channel must be 'email', 'sms', or 'whatsapp'")

    purpose = CHANNEL_TO_PURPOSE[norm_channel]
    exported: list[dict[str, str]] = []

    for gid in sorted(member_ids):
        if is_under_18(gid, age_bands=age_bands, ages=ages):
            continue
        if not consents_by_profile.get(gid, {}).get(purpose, False):
            continue
        exported.append({"golden_id": gid, "channel": norm_channel})

    if not exported:
        raise EmptyExportError("Channel consent filter removed all segment members")
    return exported


def export_segment(
    segment_id: str,
    member_ids: set[str] | list[str],
    channel: str,
    consents_by_profile: dict[str, dict[str, bool]],
    age_bands: dict[str, str] | None = None,
    ages: dict[str, int] | None = None,
    endpoint_url: str | None = None,
    api_key: str | None = None,
) -> dict[str, Any]:
    """Export consent-checked golden_ids to marketing platform (F-08)."""
    records = build_export_records(
        member_ids=member_ids,
        channel=channel,
        consents_by_profile=consents_by_profile,
        age_bands=age_bands,
        ages=ages,
    )
    export_id = str(uuid4())

    if endpoint_url:
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        response = requests.post(
            f"{endpoint_url.rstrip('/')}/api/v1/segments/{segment_id}/export",
            json={"export_id": export_id, "channel": channel, "records": records},
            headers=headers,
            timeout=10,
        )
        response.raise_for_status()

    return {"export_id": export_id, "count": len(records), "records": records}