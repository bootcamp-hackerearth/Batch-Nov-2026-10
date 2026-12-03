"""Acceptance Test T-05: Unmerge (F-04, F-05).

Scenario: A golden profile has 3 linked source records and 1 is unmerged.
Input:    Golden profile with POS-P1, ECOM-E1, LOY-L1 -> unmerge LOY-L1.
Expected: Two golden profiles, each recalculated, and MergeAudit has an 'unmerge' row.
"""

from golden.merge import merge_records
from golden.unmerge import unmerge_record
from models import SourceRecord


def test_t05_unmerge_splits_and_audits() -> None:
    records = [
        SourceRecord("pos", "P1", mobile_norm="+919876543210", name_norm="Ananya Rao"),
        SourceRecord("ecom", "E1", email_norm="a@shop.in", email_verified=True, name_norm="Ananya Rao"),
        SourceRecord("loyalty", "L1", name_norm="Wrong Person"),
    ]
    profile, links, _ = merge_records(records, match_rule="manual", score=1.0)

    rem_profile, split_profile, updated_links, audit = unmerge_record(
        golden_id=profile.golden_id,
        source_system="loyalty",
        source_id="L1",
        linked_records=records,
        existing_links=links,
        reason="false match",
    )

    assert rem_profile.golden_id != split_profile.golden_id
    assert rem_profile.name == "ANANYA RAO"
    assert split_profile.name == "WRONG PERSON"
    assert len(updated_links) == 3
    assert audit.action == "unmerge"
