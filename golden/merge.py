from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional
from uuid import UUID, uuid4

from golden.recalc import Sale, recalculate_golden
from models import GoldenProfile, IdentityLink, MergeAudit, SourceRecord


@dataclass
class MergeResult:
    profile: GoldenProfile
    links: List[IdentityLink]
    audit: MergeAudit


def merge_records(
    records: List[SourceRecord],
    match_rule: str,
    score: float,
    sales: List[Sale],
    now: datetime,
    performed_by: str = "system",
    golden_id: Optional[UUID] = None,
) -> MergeResult:
    # """Merge 2 or more source records into one new golden profile."""
    if len(records) < 2:
        raise ValueError("need at least two records to merge")
    if len({r.key for r in records}) != len(records):
        raise ValueError("the same source record was given twice")

    golden_id = golden_id or uuid4()
    profile = recalculate_golden(golden_id, records, sales, now)
    links = [IdentityLink(golden_id, r.source_system, r.source_id, match_rule, score, now)
             for r in records]
    audit = MergeAudit(
        id=uuid4(),
        action="merge",
        golden_id=golden_id,
        source_refs=[{"source_system": r.source_system, "source_id": r.source_id}
                     for r in records],
        performed_by=performed_by,
        performed_at=now,
    )
    return MergeResult(profile, links, audit)