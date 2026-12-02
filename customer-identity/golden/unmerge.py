from dataclasses import dataclass
from datetime import datetime
from typing import List
from uuid import UUID, uuid4

from golden.recalc import Sale, recalculate_golden
from models import GoldenProfile, IdentityLink, MergeAudit, SourceRecord


@dataclass
class UnmergeResult:
    original_profile: GoldenProfile
    new_profile: GoldenProfile
    remaining_links: List[IdentityLink]
    new_link: IdentityLink
    audit: MergeAudit


def unmerge_record(
    golden_id: UUID,
    records: List[SourceRecord],
    links: List[IdentityLink],
    source_system: str,
    source_id: str,
    sales: List[Sale],
    now: datetime,
    performed_by: str,
) -> UnmergeResult:
    # """records and links are the ones currently linked to golden_id."""
    target_key = (source_system, source_id)
    link_keys = {(l.source_system, l.source_id) for l in links}

    if target_key not in link_keys:
        raise LookupError("record is not linked to this golden profile")   # API: 404
    if len(links) < 2:
        raise ValueError("cannot unmerge the only link")                   # API: 422

    by_key = {r.key: r for r in records}
    if link_keys - set(by_key):
        raise ValueError("every link needs its source record")

    target = by_key[target_key]
    remaining_records = [by_key[k] for k in link_keys if k != target_key]
    remaining_links = [l for l in links if (l.source_system, l.source_id) != target_key]

    new_golden_id = uuid4()
    original_profile = recalculate_golden(golden_id, remaining_records, sales, now)
    new_profile = recalculate_golden(new_golden_id, [target], sales, now)
    new_link = IdentityLink(new_golden_id, source_system, source_id, "manual", 1.0, now)

    audit = MergeAudit(
        id=uuid4(),
        action="unmerge",
        golden_id=golden_id,
        source_refs=[{"source_system": source_system, "source_id": source_id}],
        performed_by=performed_by,
        performed_at=now,
    )
    return UnmergeResult(original_profile, new_profile, remaining_links, new_link, audit)