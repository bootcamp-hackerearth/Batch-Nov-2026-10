"""Deterministic identity matching (F-02, R-02) for RET-CP-04."""

import sys
from pathlib import Path
from uuid import uuid4

_PROJECT_DIR = Path(__file__).resolve().parent.parent
if str(_PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(_PROJECT_DIR))

from golden.recalc import recalculate_golden_profile
from matching.base import BaseMatcher
from models import GoldenProfile, IdentityLink, SourceRecord


class DeterministicMatcher(BaseMatcher):
    """Resolves customer records into golden profiles using deterministic rules (F-02)."""

    MATCH_SCORE: float = 1.0

    def __init__(self) -> None:
        super().__init__("deterministic")
        self._email_index: dict[str, str] = {}
        self._mobile_index: dict[str, str] = {}
        self._groups: dict[str, list[SourceRecord]] = {}
        self._links: dict[tuple[str, str], IdentityLink] = {}

    @staticmethod
    def check_pair(rec_a: SourceRecord, rec_b: SourceRecord) -> str | None:
        """Return 'email', 'mobile', or None for two SourceRecords (F-02, R-02)."""
        if (
            rec_a.email_verified
            and rec_b.email_verified
            and rec_a.email_norm is not None
            and rec_a.email_norm == rec_b.email_norm
        ):
            return "email"

        if rec_a.mobile_norm is not None and rec_a.mobile_norm == rec_b.mobile_norm:
            return "mobile"

        return None

    def _merge_groups(self, target_id: str, source_id: str, rule: str) -> None:
        """Merge source_id group into target_id when a record bridges two groups."""
        if target_id == source_id:
            return
        moved_records = self._groups.pop(source_id, [])
        for rec in moved_records:
            self._groups[target_id].append(rec)
            self._links[rec.primary_key] = IdentityLink(
                golden_id=target_id,
                source_system=rec.source_system,
                source_id=rec.source_id,
                match_rule=rule,
                score=self.MATCH_SCORE,
            )
            if rec.email_verified and rec.email_norm:
                self._email_index[rec.email_norm] = target_id
            if rec.mobile_norm:
                self._mobile_index[rec.mobile_norm] = target_id

    def match_and_link(self, record: SourceRecord) -> IdentityLink:
        """Match a single SourceRecord deterministically or start a new golden profile."""
        email_golden = (
            self._email_index.get(record.email_norm)
            if (record.email_verified and record.email_norm)
            else None
        )
        mobile_golden = (
            self._mobile_index.get(record.mobile_norm)
            if record.mobile_norm
            else None
        )

        if email_golden is not None:
            golden_id = email_golden
            match_rule = "email"
            if mobile_golden is not None and mobile_golden != golden_id:
                self._merge_groups(golden_id, mobile_golden, match_rule)
        elif mobile_golden is not None:
            golden_id = mobile_golden
            match_rule = "mobile"
        else:
            golden_id = str(uuid4())
            match_rule = "manual"  # Seed link for a new single-record golden profile
            self._groups[golden_id] = []

        # Upgrade seed link rule once a deterministic match joins the group
        if match_rule in {"email", "mobile"}:
            for existing in self._groups[golden_id]:
                existing_link = self._links[existing.primary_key]
                if existing_link.match_rule == "manual":
                    self._links[existing.primary_key] = IdentityLink(
                        golden_id=golden_id,
                        source_system=existing.source_system,
                        source_id=existing.source_id,
                        match_rule=match_rule,
                        score=self.MATCH_SCORE,
                    )

        link = IdentityLink(
            golden_id=golden_id,
            source_system=record.source_system,
            source_id=record.source_id,
            match_rule=match_rule,
            score=self.MATCH_SCORE,
        )
        self._groups[golden_id].append(record)
        self._links[record.primary_key] = link

        if record.email_verified and record.email_norm:
            self._email_index[record.email_norm] = golden_id
        if record.mobile_norm:
            self._mobile_index[record.mobile_norm] = golden_id

        return link

    def resolve_all(
        self, records: list[SourceRecord]
    ) -> tuple[list[GoldenProfile], list[IdentityLink]]:
        """Process a batch of records and return (golden_profiles, identity_links)."""
        for rec in records:
            self.match_and_link(rec)

        profiles = [
            recalculate_golden_profile(golden_id=gid, linked_records=recs)
            for gid, recs in self._groups.items()
        ]
        return profiles, list(self._links.values())