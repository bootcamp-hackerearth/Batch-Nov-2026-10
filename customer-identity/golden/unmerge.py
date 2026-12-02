"""Unmerge a source record from a GoldenProfile and recalculate both profiles (F-04, T-05)."""

import sys
from datetime import date
from pathlib import Path
from typing import Any
from uuid import uuid4

_PROJECT_DIR = Path(__file__).resolve().parent.parent
if str(_PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(_PROJECT_DIR))

from golden.recalc import recalculate_golden_profile
from models import GoldenProfile, IdentityLink, MergeAudit, SourceRecord


class UnmergeError(ValueError):
    """Raised when a source record cannot be split from a golden profile."""


def unmerge_record(
    golden_id: str,
    source_system: str,
    source_id: str,
    linked_records: list[SourceRecord],
    existing_links: list[IdentityLink],
    performed_by: str = "system",
    reason: str = "",
    transactions: list[dict[str, Any]] | None = None,
    as_of_date: date | None = None,
) -> tuple[GoldenProfile, GoldenProfile, list[IdentityLink], MergeAudit]:
    """Split one SourceRecord out of golden_id into a new GoldenProfile (F-04, T-05)."""
    target_key = (source_system.strip().lower(), source_id.strip())
    if len(linked_records) <= 1:
        raise UnmergeError("Cannot unmerge the only linked record on a golden profile")

    split_rec = next((r for r in linked_records if r.primary_key == target_key), None)
    if split_rec is None:
        raise KeyError(f"Record {target_key} is not linked to golden_id {golden_id}")

    remaining_records = [r for r in linked_records if r.primary_key != target_key]
    new_golden_id = str(uuid4())

    remaining_profile = recalculate_golden_profile(
        golden_id=golden_id,
        linked_records=remaining_records,
        transactions=transactions,
        as_of_date=as_of_date,
    )
    split_profile = recalculate_golden_profile(
        golden_id=new_golden_id,
        linked_records=[split_rec],
        transactions=transactions,
        as_of_date=as_of_date,
    )

    updated_links: list[IdentityLink] = []
    for link in existing_links:
        if link.primary_key == target_key:
            updated_links.append(
                IdentityLink(
                    golden_id=new_golden_id,
                    source_system=split_rec.source_system,
                    source_id=split_rec.source_id,
                    match_rule="manual",
                    score=1.0,
                )
            )
        else:
            updated_links.append(link)

    audit = MergeAudit(
        action="unmerge",
        golden_id=golden_id,
        source_refs=[
            {
                "source_system": split_rec.source_system,
                "source_id": split_rec.source_id,
                "new_golden_id": new_golden_id,
                "reason": reason.strip(),
            }
        ],
        performed_by=performed_by,
    )
    return remaining_profile, split_profile, updated_links, audit