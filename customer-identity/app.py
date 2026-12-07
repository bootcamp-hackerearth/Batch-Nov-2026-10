import re
from collections import defaultdict
from dataclasses import replace
from datetime import datetime, timedelta
from decimal import Decimal
from uuid import uuid4

from consent.consent import current_consent, is_old_enough, record_consent_change
from data.synthetic.generate import generate
from golden.merge import merge_records
from golden.recalc import Sale, recalculate_golden
from golden.unmerge import unmerge_record
from ingest.normalise import InvalidMobileError, load_records, normalise_mobile
from matching.deterministic import find_links, group_records
from matching.probabilistic import auto_close_stale, decide_review, find_probable_matches
from models import CONSENT_PURPOSES
from segments.export import export_segment, write_export_csv
from segments.refresh import (MARKETING_PURPOSES, is_refresh_due, next_scheduled_refresh,
                              refresh_due_segments, remove_withdrawn, within_24_hours)
from segments.rules import SensitiveAttributeError, build_segment

PRESET_RULE = ("total_spend_12m>=10000 AND favourite_category=Apparel "
               "AND consent.marketing_email=true")
CONDITION = re.compile(r"^\s*([\w.]+)\s*(>=|<=|!=|>|<|=)\s*(.+?)\s*$")

MENU = """
==================== MENU ====================
  1  Load the 50 sample rows (clean, match, merge)
  2  View golden profiles
  3  Review queue: decide "maybe" matches
  4  Unmerge a record from a profile
  5  Change a customer's consent
  6  Build a segment
  7  View segments
  8  Export a segment
  9  Move the clock forward (runs the 03:00 refresh)
 10  Audit log (merges and unmerges)
 11  Check a phone number
  0  Exit
"""


# ---------------- small helpers ----------------
def ask(prompt):
    """Read one line of input from the terminal."""
    return input(prompt).strip()


def pick_number(prompt, maximum):
    """Ask for a number from 1 to maximum. Returns None if blank or invalid."""
    raw = ask(prompt)
    if not raw:
        return None
    if raw.isdigit() and 1 <= int(raw) <= maximum:
        return int(raw)
    print("  Not a valid number.")
    return None


def parse_rule(text):
    """Turn 'field>=value AND field=value' into the rule dictionary used by F-07."""
    conditions = []
    for part in re.split(r"\s+AND\s+", text.strip(), flags=re.IGNORECASE):
        match = CONDITION.match(part)
        if not match:
            raise ValueError(f"cannot read the condition '{part}'")
        field, op, raw = match.groups()
        if raw.lower() in ("true", "false"):
            value = raw.lower() == "true"
        else:
            try:
                value = int(raw)
            except ValueError:
                try:
                    value = float(raw)
                except ValueError:
                    value = raw
        conditions.append({"field": field, "op": op, "value": value})
    return {"all": conditions}


def join_groups(groups, extra_pairs):
    """Join groups of records that were linked by probabilistic matching."""
    members = {i: list(g) for i, g in enumerate(groups)}
    owner = {r.key: i for i, g in members.items() for r in g}
    for key_a, key_b in extra_pairs:
        ia, ib = owner[key_a], owner[key_b]
        if ia != ib:
            for r in members[ib]:
                owner[r.key] = ia
            members[ia].extend(members[ib])
            del members[ib]
    return list(members.values())


# ---------------- the application ----------------
class App:
    def __init__(self):
        self.loaded = False
        self.ds = None
        self.now = None
        self.records = {}        # (source, id) -> SourceRecord
        self.sales = []
        self.profiles = {}       # golden_id -> GoldenProfile
        self.members = {}        # golden_id -> list of record keys
        self.links = {}          # golden_id -> list of IdentityLink
        self.profile_of = {}     # record key -> golden_id
        self.history = []        # consent history
        self.review = []         # review queue items
        self.segments = {}       # segment_id -> Segment
        self.seg_order = []
        self.seg_members = {}    # segment_id -> list of golden_ids
        self.audit = []
        self.withdrawals = []

    # ----- shared pieces -----
    def store(self, profile, group, links):
        """Save a golden profile together with its records and links."""
        gid = profile.golden_id
        self.profiles[gid] = profile
        self.members[gid] = [r.key for r in group]
        self.links[gid] = list(links)
        for r in group:
            self.profile_of[r.key] = gid

    def dob(self, gid):
        return self.ds.birth_dates[self.ds.labels[self.members[gid][0]]]

    def birth_dates(self):
        return {gid: self.dob(gid) for gid in self.members}

    def is_minor(self, gid):
        return not is_old_enough(gid, {gid: self.dob(gid)}, self.now.date())

    def sorted_ids(self):
        return sorted(self.profiles, key=lambda g: (self.profiles[g].name, str(g)))

    def describe(self, gid):
        p = self.profiles[gid]
        minor = "  [under 18]" if self.is_minor(gid) else ""
        return (f"{(p.name or '(no name)'):<18} {len(self.members[gid])} rec  "
                f"{(p.mobile or '-'):<14} spend {p.total_spend_12m:>9}  "
                f"{p.favourite_category}{minor}")

    def pick_profile(self, only_multi=False):
        """Search by name and choose one profile. Returns a golden_id or None."""
        text = ask("  Search by name (Enter = list all): ").upper()
        matches = [g for g in self.sorted_ids()
                   if text in self.profiles[g].name.upper()
                   and (not only_multi or len(self.members[g]) > 1)]
        if not matches:
            print("  No matching profiles.")
            return None
        for n, g in enumerate(matches, 1):
            print(f"  {n:2}. {self.describe(g)}")
        choice = pick_number("  Number: ", len(matches))
        return matches[choice - 1] if choice else None

    def pick_segment(self):
        if not self.seg_order:
            print("  No segments yet. Build one with option 6.")
            return None
        self.view_segments()
        choice = pick_number("  Segment number: ", len(self.seg_order))
        return self.seg_order[choice - 1] if choice else None

    def merge_profiles(self, key_a, key_b, score, performer):
        """Merge the two profiles that hold these records (after a review decision)."""
        ga, gb = self.profile_of[key_a], self.profile_of[key_b]
        if ga == gb:
            return
        keys = self.members[ga] + self.members[gb]
        group = [self.records[k] for k in keys]
        flags_a, flags_b = current_consent(self.history, ga), current_consent(self.history, gb)
        merged = merge_records(group, "probabilistic", score, self.sales, self.now, performer)
        for old in (ga, gb):
            del self.profiles[old], self.members[old], self.links[old]
        self.store(merged.profile, group, merged.links)
        self.audit.append(merged.audit)
        for purpose in sorted(CONSENT_PURPOSES):         # safest: granted only if both granted
            record_consent_change(self.history, merged.profile.golden_id, purpose,
                                  flags_a[purpose] and flags_b[purpose], "web", self.now)

    # ----- 1. load -----
    def load(self):
        """F-01 to F-05: load the rows, clean them, match them and build golden profiles."""
        if self.loaded:
            print("  The sample rows are already loaded.")
            return
        ds = generate()
        self.ds, self.now = ds, ds.now

        print("\n  A few raw rows, exactly as they arrive (messy on purpose):")
        for source, rows in ds.rows.items():
            for row in rows[:2]:
                print(f"    {source:8} {row}")

        print("\n  Cleaning (F-01, R-01):")
        records, rejected = [], []
        for source, rows in ds.rows.items():
            good, bad = load_records(source, rows, self.now)
            records.extend(good)
            rejected.extend((source, b) for b in bad)
            print(f"    {source:8} {len(rows):2} rows -> {len(good)} loaded, {len(bad)} rejected")
        for source, b in rejected:
            print(f"    rejected {source} {b['source_id']}: {b['reason']}")
        self.records = {r.key: r for r in records}

        self.sales = [Sale(s["source_system"], s["source_id"], s["category"],
                           Decimal(str(s["amount"])), s["sold_at"]) for s in ds.sales]
        spends = defaultdict(lambda: defaultdict(float))
        for s in ds.sales:
            spends[(s["source_system"], s["source_id"])][s["category"]] += s["amount"]
        spends = {key: dict(v) for key, v in spends.items()}

        print("\n  Matching (F-02, F-03, R-02, R-03):")
        links = find_links(records)
        to_merge, self.review = find_probable_matches(records, self.now, ds.addresses, spends)
        print(f"    sure matches: {sum(1 for l in links if l[2] == 'email')} by verified email, "
              f"{sum(1 for l in links if l[2] == 'mobile')} by mobile")
        print(f"    probable matches merged automatically (score 0.90+): {len(to_merge)}")
        print(f"    probable matches sent to the review queue (0.70 to 0.89): {len(self.review)}")

        groups = join_groups(group_records(records), [(a.key, b.key) for a, b, _ in to_merge])
        rules, prob = defaultdict(set), {}
        for a, b, rule in links:
            rules[a.key].add(rule)
            rules[b.key].add(rule)
        for a, b, result in to_merge:
            for key in (a.key, b.key):
                rules[key].add("probabilistic")
                prob[key] = float(result.score)

        for group in groups:
            if len(group) == 1:
                self.store(recalculate_golden(uuid4(), group, self.sales, self.now), group, [])
                continue
            used = set().union(*(rules[r.key] for r in group))
            rule = "email" if "email" in used else "mobile" if "mobile" in used else "probabilistic"
            score = 1.0 if rule != "probabilistic" else max(
                prob[r.key] for r in group if r.key in prob)
            merged = merge_records(group, rule, score, self.sales, self.now)
            self.store(merged.profile, group, merged.links)
            self.audit.append(merged.audit)

        # starting consent for each customer (this stands in for the consent platform)
        for gid, keys in self.members.items():
            customer = ds.labels[keys[0]]
            email_ok = ds.consent_email[customer]
            record_consent_change(self.history, gid, "marketing_email", email_ok,
                                  "web", datetime(2026, 11, 1))
            record_consent_change(self.history, gid, "marketing_sms",
                                  email_ok and customer % 2 == 0, "store", datetime(2026, 11, 1))

        wrong = sum(1 for keys in self.members.values()
                    if len({ds.labels[k] for k in keys}) > 1)
        print(f"\n  {len(records)} records became {len(self.profiles)} golden profiles.")
        print(f"  Profiles that mix different real customers: {wrong} "
              f"(checked against the labelled data)")
        self.loaded = True

    # ----- 2. profiles -----
    def view_profiles(self):
        ids = self.sorted_ids()
        print(f"\n  {len(ids)} golden profiles from {len(self.records)} source records\n")
        for n, g in enumerate(ids, 1):
            print(f"  {n:2}. {self.describe(g)}")
        choice = pick_number("\n  Number for details (Enter = back): ", len(ids))
        if choice:
            self.show_profile(ids[choice - 1])

    def show_profile(self, gid):
        p = self.profiles[gid]
        by_key = {(l.source_system, l.source_id): l for l in self.links[gid]}
        print(f"\n  {p.name or '(no name)'}")
        print(f"    mobile   {p.mobile or '-'}")
        print(f"    email    {p.email or '-'}")
        print(f"    seen     {p.first_seen} to {p.last_seen}")
        print(f"    spend    {p.total_spend_12m} in {p.visits_12m} visits, "
              f"favourite {p.favourite_category}")
        print("    records:")
        for k in self.members[gid]:
            link = by_key.get(k)
            how = f"linked by {link.match_rule} (score {link.score})" if link else "only record"
            print(f"      {k[0].upper():8} {k[1]:8} {how}")
        flags = current_consent(self.history, gid)
        print("    consent: " + ", ".join(f"{k}={'yes' if v else 'no'}" for k, v in flags.items()))
        if self.is_minor(gid):
            print("    under 18: excluded from marketing segments (R-07)")

    # ----- 3. review queue -----
    def review_queue(self):
        """GET review-queue and POST review-queue/{id}/decision."""
        items = [i for i in self.review if i.status == "open"]
        if not items:
            print("  The review queue is empty.")
            return
        for n, item in enumerate(items, 1):
            a, b = self.records[item.record_a], self.records[item.record_b]
            print(f"  {n}. score {item.score}  {a.source_system.upper()} {a.source_id} "
                  f"'{a.name_norm}'  <->  {b.source_system.upper()} {b.source_id} "
                  f"'{b.name_norm}'  postcode {a.postcode}")
        choice = pick_number("  Number to decide (Enter = back): ", len(items))
        if not choice:
            return
        item = items[choice - 1]
        answer = ask("  (m)erge or (k)eep separate? ").lower()
        if answer not in ("m", "k"):
            print("  Cancelled.")
            return
        reviewer = ask("  Your user id [reviewer1]: ") or "reviewer1"
        try:
            decide_review(item, "merge" if answer == "m" else "keep_separate", reviewer, self.now)
        except ValueError as error:
            print(f"  Refused: {error}")
            return
        if answer == "m":
            self.merge_profiles(item.record_a, item.record_b, float(item.score), reviewer)
            print(f"  Merged. Now {len(self.profiles)} golden profiles (see the audit log).")
        else:
            print("  Kept separate. The two profiles stay as they are.")

    # ----- 4. unmerge -----
    def unmerge(self):
        """POST golden/{id}/unmerge."""
        print("  Only profiles with 2 or more records can be unmerged.")
        gid = self.pick_profile(only_multi=True)
        if not gid:
            return
        keys = self.members[gid]
        for n, k in enumerate(keys, 1):
            r = self.records[k]
            print(f"  {n}. {k[0].upper():8} {k[1]:8} name {r.name_norm}  "
                  f"mobile {r.mobile_norm}  email {r.email_norm}")
        choice = pick_number("  Record to split away: ", len(keys))
        if not choice:
            return
        ask("  Reason: ")                                    # the API asks for it
        performer = ask("  Your user id [user42]: ") or "user42"
        key = keys[choice - 1]
        flags = current_consent(self.history, gid)
        result = unmerge_record(gid, [self.records[k] for k in keys], self.links[gid],
                                key[0], key[1], self.sales, self.now, performer)
        self.profiles[gid] = result.original_profile
        self.members[gid] = [k for k in keys if k != key]
        self.links[gid] = result.remaining_links
        self.store(result.new_profile, [self.records[key]], [result.new_link])
        self.audit.append(result.audit)
        for purpose in sorted(CONSENT_PURPOSES):
            record_consent_change(self.history, result.new_profile.golden_id, purpose,
                                  flags[purpose], "web", self.now)
        print(f"\n  Split {key[0].upper()} {key[1]} away.")
        print(f"  Original profile recalculated: spend {result.original_profile.total_spend_12m}")
        print(f"  New profile: {result.new_profile.name or '(no name)'}, "
              f"spend {result.new_profile.total_spend_12m}")
        print("  Written to the audit log.")

    # ----- 5. consent -----
    def change_consent(self):
        """PUT consent/{golden_id} (F-06, R-04)."""
        gid = self.pick_profile()
        if not gid:
            return
        flags = current_consent(self.history, gid)
        purposes = sorted(CONSENT_PURPOSES)
        for n, purpose in enumerate(purposes, 1):
            print(f"  {n}. {purpose:20} {'yes' if flags[purpose] else 'no'}")
        choice = pick_number("  Purpose to change: ", len(purposes))
        if not choice:
            return
        purpose = purposes[choice - 1]
        answer = ask("  (g)rant or (w)ithdraw? ").lower()
        if answer not in ("g", "w"):
            print("  Cancelled.")
            return
        source = ask("  Source (store/web/app/call_centre) [app]: ") or "app"
        try:
            change = record_consent_change(self.history, gid, purpose, answer == "g",
                                           source, self.now)
        except ValueError as error:
            print(f"  Rejected: {error}")
            return
        print(f"  Saved: {purpose} = {'granted' if change.granted else 'withdrawn'} "
              f"at {self.now:%d %b %H:%M} via {source}.")
        if not change.granted and purpose in MARKETING_PURPOSES:
            removed = remove_withdrawn(self.seg_members, change)
            self.withdrawals.append(change)
            for sid, members in self.seg_members.items():
                self.segments[sid] = replace(self.segments[sid], member_count=len(members))
            print(f"  Removed from {removed} segment(s) straight away (R-04).")

    # ----- 6. segments -----
    def build(self):
        """POST segments (F-07, R-05)."""
        print("  Fields: total_spend_12m, visits_12m, favourite_category, consent.<purpose>")
        print("  Example:")
        print(f"    {PRESET_RULE}")
        print("  (Try 'religion=Hindu' to see the sensitive-attribute block, R-05.)")
        text = ask("  Rule (Enter = the example): ") or PRESET_RULE
        name = ask("  Segment name [High-spend Apparel]: ") or "High-spend Apparel"
        try:
            preview = build_segment(name, parse_rule(text), "demo_user",
                                    list(self.profiles.values()), self.history,
                                    self.now, self.birth_dates())
        except SensitiveAttributeError as error:
            print(f"  REJECTED (422): {error}")
            return
        except ValueError as error:
            print(f"  Invalid rule (422): {error}")
            return
        print(f"\n  Members: {preview.segment.member_count}")
        print(f"  Sample (names masked): {preview.samples}")
        print("  Customers under 18 are always left out (R-07).")
        if ask("  Save this segment? (y/n): ").lower() == "y":
            sid = preview.segment.segment_id
            self.segments[sid] = preview.segment
            self.seg_members[sid] = list(preview.member_ids)
            self.seg_order.append(sid)
            print("  Saved.")

    def view_segments(self):
        if not self.seg_order:
            print("  No segments yet. Build one with option 6.")
            return
        for n, sid in enumerate(self.seg_order, 1):
            s = self.segments[sid]
            state = "due for refresh" if is_refresh_due(s, self.now) else "up to date"
            print(f"  {n}. {s.name:<22} {s.member_count:3} members   "
                  f"last refreshed {s.last_refreshed:%d %b %H:%M}   ({state})")

    # ----- 8. export -----
    def export(self):
        """POST segments/{id}/export (F-08, R-06)."""
        sid = self.pick_segment()
        if not sid:
            return
        channel = ask("  Channel (email/sms/whatsapp) [email]: ").lower() or "email"
        try:
            out = export_segment(self.seg_members[sid], channel, self.history)
        except ValueError as error:
            print(f"  Export refused (422): {error}")
            return
        write_export_csv(out, "export_demo.csv")
        print(f"  Exported {out.count} of {len(self.seg_members[sid])} members "
              f"to export_demo.csv  (export id {str(out.export_id)[:8]})")
        print("  Columns: golden_id, channel  (no names, emails or mobiles, R-06)")
        for row in out.rows[:3]:
            print("   ", row)

    # ----- 9. clock -----
    def advance(self):
        """Move the clock to a 03:00 IST run and do the nightly work (F-08, R-04)."""
        raw = ask("  Move forward how many days? [1]: ")
        days = int(raw) if raw.isdigit() and int(raw) > 0 else 1
        old = self.now
        self.now = next_scheduled_refresh(old).replace(tzinfo=None) + timedelta(days=days - 1)
        print(f"  Clock moved from {old:%d %b %H:%M} to {self.now:%d %b %Y %H:%M} IST.")
        closed = auto_close_stale(self.review, self.now)
        if closed:
            print(f"  {closed} review item(s) waited 30+ days and were closed (records stay separate).")
        results = refresh_due_segments([self.segments[s] for s in self.seg_order],
                                       list(self.profiles.values()), self.history,
                                       self.now, self.birth_dates())
        if not results:
            print("  No segments were due for refresh.")
        for r in results:
            sid = r.segment.segment_id
            print(f"  Refreshed '{r.segment.name}': {self.segments[sid].member_count} "
                  f"-> {r.segment.member_count} members")
            self.segments[sid] = r.segment
            self.seg_members[sid] = r.member_ids
        for c in self.withdrawals:
            print(f"  Consent withdrawn {c.changed_at:%d %b %H:%M}: gone from segments, "
                  f"within 24 hours = {within_24_hours(c.changed_at, self.now)}")
        self.withdrawals.clear()

    # ----- 10. audit -----
    def show_audit(self):
        if not self.audit:
            print("  Nothing recorded yet.")
            return
        for a in self.audit:
            refs = ", ".join(f"{r['source_system'].upper()} {r['source_id']}" for r in a.source_refs)
            print(f"  {a.performed_at:%d %b %H:%M}  {a.action:8} {str(a.golden_id)[:8]}  "
                  f"by {a.performed_by:10} {refs}")

    # ----- 11. phone check -----
    def check_phone(self):
        """R-01: show how a phone number is cleaned."""
        raw = ask("  Phone number: ")
        try:
            result = normalise_mobile(raw)
        except InvalidMobileError:
            print("  Rejected: not a valid phone number (R-01)")
            return
        print(f"  Output: {result}" if result else "  Rejected: no number entered")


def main():
    app = App()
    actions = {"1": app.load, "2": app.view_profiles, "3": app.review_queue,
               "4": app.unmerge, "5": app.change_consent, "6": app.build,
               "7": app.view_segments, "8": app.export, "9": app.advance,
               "10": app.show_audit, "11": app.check_phone}
    print("Customer Segmentation & Profiling: Sprint 1 demo")
    print("All data is made up and kept in memory. Start with option 1.")
    try:
        while True:
            if app.loaded:
                print(f"\nClock: {app.now:%d %b %Y %H:%M} IST")
            print(MENU)
            choice = ask("Choose: ")
            if choice == "0":
                break
            action = actions.get(choice)
            if action is None:
                print("  Please choose a number from the menu.")
            elif not app.loaded and choice not in ("1", "11"):
                print("  Load the sample rows first (option 1).")
            else:
                action()
    except (KeyboardInterrupt, EOFError):
        print()
    print("Goodbye.")


if __name__ == "__main__":
    main()