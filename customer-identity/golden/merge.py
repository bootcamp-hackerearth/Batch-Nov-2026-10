"""Merge source records into a GoldenProfile with audit logging (F-04)."""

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


def merge_records(
    records: list[SourceRecord],
    golden_id: str | None = None,
    match_rule: str = "probabilistic",
    score: float = 1.0,
    performed_by: str = "system",
    transactions: list[dict[str, Any]] | None = None,
    as_of_date: date | None = None,
) -> tuple[GoldenProfile, list[IdentityLink], MergeAudit]:
    """Merge source records into one GoldenProfile and log a MergeAudit row (F-04)."""
    if not records:
        raise ValueError("At least one SourceRecord is required to merge")

    gid = golden_id or str(uuid4())
    profile = recalculate_golden_profile(
        golden_id=gid,
        linked_records=records,
        transactions=transactions,
        as_of_date=as_of_date,
    )
    links = [
        IdentityLink(
            golden_id=gid,
            source_system=rec.source_system,
            source_id=rec.source_id,
            match_rule=match_rule,
            score=score,
        )
        for rec in records
    ]
    audit = MergeAudit(
        action="merge",
        golden_id=gid,
        source_refs=[
            {"source_system": rec.source_system, "source_id": rec.source_id}
            for rec in records
        ],
        performed_by=performed_by,
    )
    return profile, links, audit