"""End-to-end demo entrypoint for RET-CP-04 (Customer Segmentation & Profiling).

Runs F-01 through F-08 in sequence for Sprint 1 / External Review #1 demo.
"""

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

_PROJECT_DIR = Path(__file__).resolve().parent
if str(_PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(_PROJECT_DIR))

from consent.consent import ConsentManager
from golden.merge import merge_records
from golden.unmerge import unmerge_record
from ingest.normalise import ingest_batch
from matching.deterministic import DeterministicMatcher
from matching.probabilistic import ProbabilisticMatcher
from models import Segment
from segments.export import export_segment
from segments.refresh import refresh_segment
from segments.rules import preview_segment


def run_pipeline() -> None:
    print("=== RET-CP-04: Customer Segmentation & Profiling (End-to-End Demo) ===\n")

    # 1. F-01: Ingest customer records from POS, E-commerce, and Loyalty
    print("1. [F-01] Ingesting & normalising records...")
    pos_loaded, pos_rejected = ingest_batch(
        "pos",
        [
            {
                "source_id": "POS-101",
                "mobile": "098765 43210",  # T-01 -> +919876543210
                "email": "Ananya.Rao@Shop.IN",
                "email_verified": True,
                "name": "Ananya, Rao!",
                "postcode": "560001",
            },
            {
                "source_id": "POS-102",
                "mobile": "12345",  # R-01: < 10 digits -> rejected
                "name": "Invalid Phone",
            },
            {
                "source_id": "POS-103",
                "mobile": "+919811111111",
                "name": "Rohan Mehta",
                "postcode": "560001",
            },
        ],
    )
    ecom_loaded, _ = ingest_batch(
        "ecom",
        [
            {
                "account_id": "ECOM-201",
                "email": "ananya.rao@shop.in",
                "email_verified": True,
                "name": "A. Rao",
                "postcode": "560001",
            },
            {
                "account_id": "ECOM-202",
                "phone": "9822222222",
                "name": "Rohan Mehtaa",
                "postcode": "560001",
            },
        ],
    )
    loy_loaded, _ = ingest_batch(
        "loyalty",
        [
            {
                "member_id": "LOY-301",
                "mobile_hash": "hash_9911",
                "mobile": "+919833333333",
                "name": "Kabir Verma",
                "postcode": "400001",
            }
        ],
    )
    all_records = pos_loaded + ecom_loaded + loy_loaded
    print(f"   Loaded: {len(all_records)} | Rejected: {len(pos_rejected)}\n")

    # 2. F-02: Deterministic matching
    print("2. [F-02] Running deterministic matching...")
    det_matcher = DeterministicMatcher()
    golden_profiles, det_links = det_matcher.resolve_all(all_records)
    print(f"   Golden profiles after deterministic match: {len(golden_profiles)} (from {len(all_records)} records)\n")

    # 3. F-03: Probabilistic matching & review queue
    print("3. [F-03] Running probabilistic scoring on non-deterministic pair...")
    prob_matcher = ProbabilisticMatcher()
    pos_rohan = next(r for r in all_records if r.source_id == "POS-103")
    ecom_rohan = next(r for r in all_records if r.source_id == "ECOM-202")
    prob_result = prob_matcher.score_pair(
        pos_rohan,
        ecom_rohan,
        address_a="12 MG Road",
        address_b="12 MG Road",
        spend_a={"Apparel": 12000.0},
        spend_b={"Apparel": 6000.0},
    )
    print(f"   Pair (POS-103, ECOM-202) -> score & action: {prob_result}\n")

    # 4. F-04 & F-05: Merge, Recalculate, and Unmerge with Audit
    print("4. [F-04 & F-05] Merge, Golden Profile recalculation, and Unmerge audit...")
    ananya_recs = [r for r in all_records if r.source_id in {"POS-101", "ECOM-201"}]
    kabir_rec = next(r for r in all_records if r.source_id == "LOY-301")

    sample_txns = [
        {
            "source_system": "pos",
            "source_id": "POS-101",
            "tx_date": datetime.now(timezone.utc).date(),
            "amount": 15000.0,
            "category": "Apparel",
        }
    ]
    merged_profile, merged_links, merge_audit = merge_records(
        ananya_recs + [kabir_rec],
        match_rule="manual",
        score=1.0,
        performed_by="demo_user",
        transactions=sample_txns,
    )
    rem_profile, split_profile, _, unmerge_audit = unmerge_record(
        golden_id=merged_profile.golden_id,
        source_system="loyalty",
        source_id="LOY-301",
        linked_records=ananya_recs + [kabir_rec],
        existing_links=merged_links,
        performed_by="demo_user",
        reason="distinct customer",
        transactions=sample_txns,
    )
    print(f"   Merged audit action: {merge_audit.action} | Unmerged audit action: {unmerge_audit.action}")
    print(f"   Profile 1: {rem_profile.name} (spend={rem_profile.total_spend_12m}, cat={rem_profile.favourite_category})")
    print(f"   Profile 2 (split): {split_profile.name}\n")

    # 5. F-06: Consent & Under-18 governance
    print("5. [F-06] Recording consent & checking age governance...")
    cm = ConsentManager()
    now = datetime.now(timezone.utc)
    cm.record_change(rem_profile.golden_id, "marketing_email", True, "web", changed_at=now)
    cm.record_change(split_profile.golden_id, "marketing_email", True, "store", changed_at=now)

    # Mark split_profile as under_18 to demonstrate R-07 / T-08 exclusion
    age_bands = {rem_profile.golden_id: "25-34", split_profile.golden_id: "under_18"}
    consents_map = {
        rem_profile.golden_id: cm.get_latest_flags(rem_profile.golden_id, as_of=now),
        split_profile.golden_id: cm.get_latest_flags(split_profile.golden_id, as_of=now),
    }
    print(f"   Consent map recorded for {len(consents_map)} profiles.\n")

    # 6. F-07: Segment builder & masked preview
    print("6. [F-07] Building segment & masked preview...")
    rule_json = {
        "logic": "AND",
        "conditions": [
            {"field": "total_spend_12m", "op": ">=", "value": 10000},
            {"field": "favourite_category", "op": "=", "value": "Apparel"},
            {"field": "consent.marketing_email", "op": "=", "value": True},
        ],
    }
    profiles_pool = [rem_profile, split_profile]
    count, samples = preview_segment(rule_json, profiles_pool, consents_map, age_bands=age_bands)
    print(f"   Preview count: {count} | Samples (masked): {samples}\n")

    # 7. F-08: Segment refresh, consent withdrawal propagation, & PII-free export
    print("7. [F-08] Refreshing segment & exporting (PII-free)...")
    seg = Segment(name="High Spend Apparel Email", rule_json=rule_json, owner="analyst_01")
    seg, members = refresh_segment(seg, profiles_pool, consents_map, age_bands=age_bands)
    export_res = export_segment(seg.segment_id, members, "email", consents_map, age_bands=age_bands)
    print(f"   Refreshed member_count: {seg.member_count}")
    print(f"   Exported payload (no PII): {export_res['records']}")

    # Propagate consent withdrawal within 24h (R-04, T-06)
    cm.record_change(
        rem_profile.golden_id,
        "marketing_email",
        False,
        "app",
        changed_at=now + timedelta(hours=1),
    )
    after_withdrawal = cm.propagate_withdrawals(
        {seg.segment_id: members},
        {seg.segment_id: "email"},
        test_clock=now + timedelta(hours=2),
        age_bands=age_bands,
    )
    print(f"   Members after consent withdrawal: {after_withdrawal[seg.segment_id]}")
    print("\n=== Demo Complete ===")


if __name__ == "__main__":
    run_pipeline()