import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from consent.consent import ConsentManager
from golden.merge import merge_records
from golden.recalc import recalculate_golden_profile
from golden.unmerge import unmerge_record
from ingest.normalise import ingest_batch
from matching.deterministic import DeterministicMatcher
from matching.probabilistic import ProbabilisticMatcher
from models import Segment
from segments.export import EmptyExportError, export_segment
from segments.refresh import refresh_segment
from segments.rules import preview_segment


class DemoApplication:
    def __init__(self):
        self.records = []
        self.rejected_records = []
        self.profiles = []
        self.links = []
        self.groups = {}
        self.probabilistic_matcher = ProbabilisticMatcher()
        self.consent_manager = ConsentManager()
        self.consents = {}
        self.age_bands = {}
        self.segment = None
        self.segment_members = set()
        self.transactions = [
            {"source_system": "pos", "source_id": "POS-101", "tx_date": date.today(), "amount": 15000, "category": "Apparel"},
            {"source_system": "pos", "source_id": "POS-103", "tx_date": date.today(), "amount": 6500, "category": "Grocery"},
            {"source_system": "pos", "source_id": "POS-104", "tx_date": date.today(), "amount": 18000, "category": "Apparel"},
        ]

    def load_sample_data(self):
        if self.records:
            print("Sample records are already loaded.")
            return
        print("\n[F-01] CUSTOMER DATA INGESTION")
        pos_ok, pos_bad = ingest_batch("pos", [
            {"source_id": "POS-101", "mobile": "098765 43210", "email": "Ananya.Rao@Shop.IN", "email_verified": True, "name": "Ananya Rao", "postcode": "560001"},
            {"source_id": "POS-103", "mobile": "+919811111111", "name": "Rohan Mehta", "postcode": "560001"},
            {"source_id": "POS-104", "mobile": "+919822222222", "email": "meera@shop.in", "email_verified": True, "name": "Meera Nair", "postcode": "600001"},
        ])
        ecom_ok, ecom_bad = ingest_batch("ecom", [
            {"account_id": "ECOM-201", "email": "ananya.rao@shop.in", "email_verified": True, "name": "A. Rao", "postcode": "560001"},
            {"account_id": "ECOM-202", "phone": "9823333333", "name": "Rohan Mehtaa", "postcode": "560001"},
        ])
        loy_ok, loy_bad = ingest_batch("loyalty", [
            {"member_id": "LOY-301", "mobile_hash": "hash_ananya_01", "mobile": "+919876543210", "name": "Ananya Rao", "postcode": "560001"},
        ])
        self.records = pos_ok + ecom_ok + loy_ok
        self.rejected_records = pos_bad + ecom_bad + loy_bad
        print(f"Total loaded: {len(self.records)} | Total rejected: {len(self.rejected_records)}")
        for item in self.rejected_records:
            print("Rejected:", item["reason"], "| Row:", item["row"])

    def run_deterministic_matching(self):
        if not self.records:
            print("Please choose option 1 first.")
            return
        print("\n[F-02] DETERMINISTIC CUSTOMER MATCHING")
        _, self.links = DeterministicMatcher().resolve_all(self.records)
        records_by_key = {r.primary_key: r for r in self.records}
        self.groups = defaultdict(list)
        for link in self.links:
            self.groups[link.golden_id].append(records_by_key[link.primary_key])

        self.profiles = [
            recalculate_golden_profile(golden_id=gid, linked_records=recs, transactions=self.transactions)
            for gid, recs in self.groups.items()
        ]
        print(f"Source records: {len(self.records)} -> Golden profiles: {len(self.profiles)}")

        for profile in self.profiles:
            flags = {
                "marketing_email": profile.name != "MEERA NAIR",
                "marketing_sms": True,
                "marketing_whatsapp": True,
                "analytics": True,
            }
            self.consents[profile.golden_id] = flags
            for purpose, granted in flags.items():
                self.consent_manager.record_change(profile.golden_id, purpose, granted, "web")
            self.age_bands[profile.golden_id] = "25-34"
        print("Demo consent records created (Meera opted out of marketing_email).")

    def run_probabilistic_matching(self):
        if not self.records:
            print("Please choose option 1 first.")
            return
        print("\n[F-03] PROBABILISTIC MATCHING")
        rohan_pos = next(r for r in self.records if r.source_id == "POS-103")
        rohan_ecom = next(r for r in self.records if r.source_id == "ECOM-202")
        result = self.probabilistic_matcher.score_pair(
            rohan_pos, rohan_ecom,
            address_a="12 MG Road", address_b="12 MG Road",
            spend_a={"Apparel": 10000}, spend_b={"Electronics": 10000},
        )
        if result is None:
            print("Records did not qualify as a candidate.")
        else:
            score, action = result
            print(f"Candidate: {rohan_pos.source_id} & {rohan_ecom.source_id} | Score: {score:.3f} | Action: {action.upper()}")
        print("Thresholds: >=0.90 Auto-merge | 0.70-0.89 Review | <0.70 No match")

    def view_profiles(self):
        if not self.profiles:
            print("Please choose option 2 first.")
            return
        print("\n[F-05] GOLDEN CUSTOMER PROFILES")
        for i, p in enumerate(self.profiles, start=1):
            linked = len(self.groups.get(p.golden_id, []))
            print(
                f"\n{i}. {p.name} (ID: {p.golden_id[:8]}..., Links: {linked})\n"
                f"   Mobile: {p.mobile or 'N/A'} | Email: {p.email or 'N/A'}\n"
                f"   Spend 12m: Rs. {p.total_spend_12m} | Visits: {p.visits_12m} | Fav: {p.favourite_category or 'N/A'}"
            )

    def demonstrate_merge_unmerge(self):
        if not self.records:
            print("Please choose option 1 first.")
            return
        print("\n[F-04] MERGE AND UNMERGE")
        ananya_recs = [r for r in self.records if r.source_id in {"POS-101", "ECOM-201", "LOY-301"}]
        merged, links, merge_audit = merge_records(
            ananya_recs, match_rule="email", score=1.0, performed_by="demo_user", transactions=self.transactions
        )
        print(f"Merged: {merged.name} | Links: {len(links)} | Audit: {merge_audit.action}")

        rem, sep, _, unmerge_audit = unmerge_record(
            golden_id=merged.golden_id, source_system="loyalty", source_id="LOY-301",
            linked_records=ananya_recs, existing_links=links,
            performed_by="demo_user", reason="Demo unmerge", transactions=self.transactions,
        )
        print(f"Unmerged -> Remaining: {rem.name} (2 links) | Split: {sep.name} (1 link) | Audit: {unmerge_audit.action}")

    def manage_consent(self):
        if not self.profiles:
            print("Please choose option 2 first.")
            return
        print("\n[F-06] CUSTOMER CONSENT")
        for i, p in enumerate(self.profiles, start=1):
            print(f"{i}. {p.name} ({p.golden_id[:8]}...)")
        try:
            profile = self.profiles[int(input("Select customer number: ")) - 1]
        except (ValueError, IndexError):
            print("Invalid selection.")
            return

        purposes = ["marketing_email", "marketing_sms", "marketing_whatsapp", "analytics"]
        purpose = input(f"Enter purpose ({', '.join(purposes)}): ").strip().lower()
        if purpose not in purposes:
            print("Invalid consent purpose.")
            return
        answer = input("Grant consent? (y/n): ").strip().lower()
        if answer not in {"y", "n"}:
            print("Enter y or n.")
            return

        granted = answer == "y"
        event = self.consent_manager.record_change(profile.golden_id, purpose, granted, "app")
        self.consents[profile.golden_id] = self.consent_manager.get_latest_flags(profile.golden_id)
        print(f"Consent updated: {purpose}={granted} at {event.changed_at.isoformat()}")

        if purpose.startswith("marketing_") and not granted and self.segment_members and self.segment:
            updated = self.consent_manager.propagate_withdrawals(
                {self.segment.segment_id: self.segment_members}, {self.segment.segment_id: purpose}
            )
            self.segment_members = updated[self.segment.segment_id]
            print("Updated active segment membership.")

    def build_segment(self):
        if not self.profiles:
            print("Please choose option 2 first.")
            return
        print("\n[F-07] SEGMENT BUILDER & MASKED PREVIEW")
        rule_json = {
            "logic": "AND",
            "conditions": [
                {"field": "total_spend_12m", "op": ">=", "value": 10000},
                {"field": "favourite_category", "op": "=", "value": "Apparel"},
                {"field": "consent.marketing_email", "op": "=", "value": True},
            ],
        }
        count, samples = preview_segment(rule_json, self.profiles, self.consents, age_bands=self.age_bands)
        print(f"Matching count: {count} | Masked samples: {samples}")
        self.segment = Segment(name="High Spend Apparel Email Customers", rule_json=rule_json, owner="demo_analyst")
        print("Segment created. Use option 8 to refresh.")

    def refresh_segments(self):
        if not self.segment:
            print("Please choose option 7 first.")
            return
        print("\n[F-08] SEGMENT REFRESH")
        self.segment, self.segment_members = refresh_segment(
            self.segment, self.profiles, self.consents, age_bands=self.age_bands
        )
        print(f"Segment: {self.segment.name} | Count: {self.segment.member_count} | Members: {sorted(self.segment_members)}")

    def export_segment_data(self):
        if not self.segment or not self.segment_members:
            print("Please build (7) and refresh (8) a segment first.")
            return
        channel = input("Export channel (email/sms/whatsapp): ").strip().lower()
        try:
            result = export_segment(
                self.segment.segment_id, self.segment_members, channel, self.consents, age_bands=self.age_bands
            )
            print(f"Export count: {result['count']} | Payload (no PII): {result['records']}")
        except (ValueError, EmptyExportError) as error:
            print("Export not completed:", error)


def show_menu():
    print("\n" + "=" * 54)
    print("  RET-CP-04: Customer Segmentation & Profiling (S1)")
    print("=" * 54)
    print(
        "1. Load & normalise data      6. Manage consent\n"
        "2. Deterministic matching     7. Build & preview segment\n"
        "3. Probabilistic matching     8. Refresh segment\n"
        "4. View Golden Profiles       9. Export segment (no PII)\n"
        "5. Merge & Unmerge demo       0. Exit"
    )
    print("-" * 54)


def main():
    app = DemoApplication()
    actions = {
        "1": app.load_sample_data,
        "2": app.run_deterministic_matching,
        "3": app.run_probabilistic_matching,
        "4": app.view_profiles,
        "5": app.demonstrate_merge_unmerge,
        "6": app.manage_consent,
        "7": app.build_segment,
        "8": app.refresh_segments,
        "9": app.export_segment_data,
    }
    while True:
        show_menu()
        choice = input("Enter choice (0-9): ").strip()
        if choice == "0":
            print("Goodbye!")
            break
        action = actions.get(choice)
        if action:
            try:
                action()
            except Exception as error:
                print(f"Error: {error}")
        else:
            print("Invalid choice (0-9).")
        input("\nPress Enter to continue...")


if __name__ == "__main__":
    main()
