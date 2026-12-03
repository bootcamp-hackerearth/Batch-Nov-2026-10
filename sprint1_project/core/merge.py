"""F-04 Merge / unmerge and the matching run (identity resolution)."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta
from typing import Hashable, Iterable, Iterator, NamedTuple

from core import config
from core.clock import now
from core.decorators import timed
from core.exceptions import MergeError, NotFoundError
from core.golden_profile import GoldenProfileBuilder
from core.matching import Decision, MatchEngine, MatchResult
from core.models import IdentityLink, MergeAudit, RecordKey, ReviewItem
from core.storage import Database


class UnionFind:
    """Groups items that are linked together (a classic disjoint-set structure)."""

    def __init__(self, items: Iterable[Hashable] = ()) -> None:
        self._parent: dict[Hashable, Hashable] = {i: i for i in items}

    def find(self, x: Hashable) -> Hashable:
        while self._parent[x] != x:
            self._parent[x] = self._parent[self._parent[x]]
            x = self._parent[x]
        return x

    def union(self, a: Hashable, b: Hashable) -> None:
        self._parent[self.find(a)] = self.find(b)

    def groups(self) -> dict[Hashable, list]:
        out: dict[Hashable, list] = defaultdict(list)
        for item in self._parent:
            out[self.find(item)].append(item)
        return out

    def __contains__(self, item: Hashable) -> bool:
        return item in self._parent

    def __len__(self) -> int:
        return len(self._parent)


class MatchSummary(NamedTuple):
    created: int
    merged: int
    queued_for_review: int


class IdentityResolver:
    def __init__(self, db: Database, engine: MatchEngine | None = None,
                 builder: GoldenProfileBuilder | None = None) -> None:
        self._db = db
        self._engine = engine or MatchEngine()
        self._builder = builder or GoldenProfileBuilder()

    def __repr__(self) -> str:
        return f"IdentityResolver({self._db!r})"

    # ---- helpers --------------------------------------------------------------------
    def _audit(self, action: str, golden_id: str, refs: Iterable, by: str) -> None:
        self._db.audit.append(MergeAudit(len(self._db.audit) + 1, action, golden_id,
                                         [str(r) for r in refs], by, now()))

    def refresh_profiles(self) -> None:
        grouped = defaultdict(list)
        for key, link in self._db.links.items():
            rec = self._db.records.get(key)
            if rec:
                grouped[link.golden_id].append(rec)
        self._db.profiles = {gid: self._builder.build(gid, recs)
                             for gid, recs in sorted(grouped.items())}

    def _absorb(self, keep: str, other: str, by: str) -> None:
        """Move everything from `other` into `keep`. Source records stay linked."""
        for link in self._db.links.values():
            if link.golden_id == other:
                link.golden_id = keep
        for consent in self._db.consents:
            if consent.golden_id == other:
                consent.golden_id = keep
        self._audit("merge", keep, [other], by)

    def close_stale_reviews(self) -> int:
        limit = datetime.now() - timedelta(days=config.REVIEW_AUTO_CLOSE_DAYS)
        closed = 0
        for item in self._db.review_queue:
            if item.is_pending and datetime.fromisoformat(item.created_at) < limit:
                item.status = "closed"
                closed += 1
        return closed

    # ---- main matching run ------------------------------------------------------------
    @timed
    def run_matching(self, by: str = "system") -> MatchSummary:
        db = self._db
        self.close_stale_reviews()
        uf = UnionFind(db.records)
        first: dict[str, RecordKey] = {}
        for key, link in db.links.items():                 # keep existing golden groups together
            if key in uf:
                if link.golden_id in first:
                    uf.union(key, first[link.golden_id])
                else:
                    first[link.golden_id] = key

        best: dict[RecordKey, MatchResult] = {}
        seen = {item.pair for item in db.review_queue}      # set: never queue the same pair twice
        queued = 0
        for pair in self._engine.candidate_pairs(db.records.values(), db.no_merge):
            if pair.decision is Decision.AUTO:
                uf.union(pair.a, pair.b)
                for k in (pair.a, pair.b):
                    if k not in best or pair.result.score > best[k].score:
                        best[k] = pair.result
            elif (pair.a, pair.b) not in seen:
                db.review_queue.append(ReviewItem(pair.a, pair.b, pair.result.score, "pending", now()))
                queued += 1

        created = merged = 0
        for keys in uf.groups().values():
            gids = sorted({db.links[k].golden_id for k in keys if k in db.links})
            if gids:
                gid = gids[0]
            else:
                gid = db.next_golden_id()
                created += 1
                self._audit("create", gid, keys, by)
            for other in gids[1:]:
                self._absorb(gid, other, by)
                merged += 1
            for k in keys:
                if k not in db.links:
                    res = best.get(k, MatchResult(1.0, "seed"))
                    db.links[k] = IdentityLink(gid, k.system, k.id, res.rule, res.score, now())
        self.refresh_profiles()
        return MatchSummary(created, merged, queued)

    # ---- manual actions ---------------------------------------------------------------
    def pending_reviews(self) -> Iterator[tuple[int, ReviewItem]]:
        return ((i, item) for i, item in enumerate(self._db.review_queue) if item.is_pending)

    def resolve_review(self, index: int, approve: bool, by: str = "cli") -> None:
        try:
            item = self._db.review_queue[index]
        except IndexError:
            raise NotFoundError(f"No review item {index}") from None
        if not item.is_pending:
            raise MergeError("That review item is already resolved")
        if approve:
            ga, gb = self._db.links[item.a].golden_id, self._db.links[item.b].golden_id
            if ga != gb:
                self._absorb(ga, gb, by)
            self.refresh_profiles()
        item.status = "approved" if approve else "rejected"

    def merge_profiles(self, keep: str, other: str, by: str = "cli") -> None:
        profiles = self._db.profiles
        if keep == other or keep not in profiles or other not in profiles:
            raise MergeError("Need two different existing golden ids")
        self._absorb(keep, other, by)
        self.refresh_profiles()

    def unmerge(self, key: RecordKey, by: str = "cli") -> str:
        link = self._db.links.get(key)
        if link is None:
            raise NotFoundError(f"Source record {key} is not linked")
        if len(self._db.links_by_golden()[link.golden_id]) < 2:
            raise MergeError("That profile has only one source record")
        old = link.golden_id
        link.golden_id = self._db.next_golden_id()
        link.match_rule, link.score = "manual_unmerge", 1.0
        self._db.no_merge.add(key)
        self._audit("unmerge", old, [key], by)
        self.refresh_profiles()
        return link.golden_id
