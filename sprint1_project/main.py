"""RET-CP-04 Customer Segmentation & Profiling - Sprint 1 CLI."""
from __future__ import annotations

import argparse
import sys
from typing import Callable

from core import config
from core.decorators import TIMINGS
from core.exceptions import RetError
from core.models import RecordKey
from core.segments import OPS, Condition
from core.services import Services
from core.storage import JsonStorage, Session, Storage

SAMPLE = "data/sample_data.json"


class CLIApp:
    """The menu. Storage and input/output are injected, so tests can drive it without a terminal."""

    MENU: tuple[tuple[str, str], ...] = (
        ("Ingest customer records (F-01)", "ingest"),
        ("Run matching and build golden profiles (F-02/03/04/05)", "match"),
        ("Review uncertain matches (F-03)", "review"),
        ("View golden profiles", "profiles"),
        ("Set consent (F-06)", "consent"),
        ("Create segment (F-07)", "new_segment"),
        ("List segments", "segments"),
        ("Refresh all segments (F-08)", "refresh"),
        ("Export segment (F-08)", "export"),
        ("Unmerge a source record (F-04)", "unmerge"),
    )

    def __init__(self, storage: Storage, read: Callable[[str], str] = input,
                 write: Callable[..., None] = print) -> None:
        self._storage = storage
        self._read = read
        self._write = write

    # ---- helpers ----------------------------------------------------------------------
    def _ask(self, prompt: str) -> str:
        return self._read(prompt).strip()

    def _show_menu(self) -> None:
        self._write("\n=== Customer Segmentation & Profiling ===")
        for i, (label, _) in enumerate(self.MENU, 1):
            self._write(f"{i:>2}. {label}")
        self._write(" 0. Exit")

    def _execute(self, handler: Callable[[Services], None]) -> None:
        """Run one command inside a Session: saved on success, discarded on error."""
        try:
            with Session(self._storage) as db:
                handler(Services(db))
        except RetError as e:
            self._write("Error:", e)

    def run(self) -> None:
        try:
            while True:
                self._show_menu()
                choice = self._ask("Choose: ")
                if choice == "0":
                    return
                if not choice.isdigit() or not 1 <= int(choice) <= len(self.MENU):
                    self._write("Invalid choice")
                    continue
                self._execute(getattr(self, f"cmd_{self.MENU[int(choice) - 1][1]}"))
        except (EOFError, KeyboardInterrupt):
            self._write("\nBye")

    # ---- commands (each receives the Services for one session) ---------------------------
    def cmd_ingest(self, svc: Services) -> None:
        path = self._ask(f"JSON file [{SAMPLE}]: ") or SAMPLE
        loaded, skipped = svc.ingestor.run(svc.ingestor.read_file(path))
        self._write(f"Loaded {loaded}, skipped {skipped}")
        for msg in svc.ingestor.errors:
            self._write("  skipped:", msg)

    def cmd_match(self, svc: Services) -> None:
        summary = svc.resolver.run_matching()
        self._write(dict(summary._asdict()))
        self._write(f"(took {TIMINGS['IdentityResolver.run_matching'][-1]:.1f} ms)")

    def cmd_review(self, svc: Services) -> None:
        pending = list(svc.resolver.pending_reviews())
        if not pending:
            self._write("Review queue is empty")
            return
        for i, item in pending:
            self._write(f"[{i}] {item.a}  <->  {item.b}   score={item.score}")
        idx = self._ask("Item number to resolve (blank to go back): ")
        if not idx.isdigit():
            return
        decision = self._ask("approve or reject? ").lower()
        svc.resolver.resolve_review(int(idx), decision == "approve")
        self._write("Done")

    def cmd_profiles(self, svc: Services) -> None:
        if not svc.db.profiles:
            self._write("No golden profiles yet. Run ingest and matching first.")
        for p in sorted(svc.db.profiles.values()):
            flags = svc.consent.current(p.golden_id)
            on = [k for k, v in flags.items() if v] or ["none"]
            self._write(f"{p.golden_id} | {p.name:<14} | {p.mobile:<14} | {p.email:<20} | "
                        f"spend={p.total_spend_12m:<8} visits={p.visits_12m:<3} {p.favourite_category:<12} "
                        f"age={p.age_band:<6} | consent: {', '.join(on)}")

    def cmd_consent(self, svc: Services) -> None:
        gid = self._ask("Golden id (e.g. G-0001): ")
        self._write("Purposes:", ", ".join(config.CONSENT_PURPOSES))
        purpose = self._ask("Purpose: ")
        granted = self._ask("Grant? (y/n): ").lower() == "y"
        svc.consent.set(gid, purpose, granted)
        self._write("Consent recorded")

    def cmd_new_segment(self, svc: Services) -> None:
        name = self._ask("Segment name: ")
        self._write("Enter rules as: field op value   (e.g. total_spend_12m >= 10000). Blank line to finish.")
        self._write("Fields: total_spend_12m, visits_12m, favourite_category, age_band, consent.marketing_email")
        conditions: list[Condition] = []
        while True:
            line = self._ask("rule> ")
            if not line:
                break
            try:
                conditions.append(Condition.parse(line))
            except RetError as e:
                self._write(e, "| operators:", " ".join(OPS))
        seg = svc.segments.create(name, conditions)
        self._write(f"Created {seg.segment_id} with {svc.segments.refresh(seg)} members")

    def cmd_segments(self, svc: Services) -> None:
        if not len(svc.segments):
            self._write("No segments yet")
        for s in svc.segments:
            rules = " AND ".join(str(c) for c in svc.segments.conditions_of(s))
            self._write(f"{s.segment_id} | {s.name:<20} | members={len(s)} | refreshed={s.last_refreshed} | {rules}")

    def cmd_refresh(self, svc: Services) -> None:
        self._write(svc.segments.refresh_all())

    def cmd_export(self, svc: Services) -> None:
        sid = self._ask("Segment id: ")
        channel = self._ask(f"Channel {config.CHANNELS}: ")
        out = f"{sid}_{channel}.csv"
        self._write(f"Exported {svc.exporter.export(sid, channel, out)} rows to {out}")

    def cmd_unmerge(self, svc: Services) -> None:
        system = self._ask("Source system (pos/ecommerce/loyalty): ")
        sid = self._ask("Source id: ")
        self._write("New golden id:", svc.resolver.unmerge(RecordKey(system, sid)))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", action="store_true",
                        help="refresh all segments and exit (daily 03:00 IST job)")
    args = parser.parse_args()
    storage = JsonStorage(config.STORE_PATH)
    if args.refresh:
        try:
            with Session(storage) as db:
                print(Services(db).segments.refresh_all())
        except RetError as e:
            print("Error:", e)
            return 1
        return 0
    CLIApp(storage).run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
