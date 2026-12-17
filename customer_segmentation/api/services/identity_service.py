"""Identity resolution: matching run, golden profiles, review queue, unmerge (F-02 to F-05)."""
from __future__ import annotations

from collections import defaultdict
from datetime import timedelta

from flask import current_app
from sqlalchemy import select

from app.exceptions import ConflictError, NotFoundError
from app.extensions import db
from app.models import Consent, IdentityLink, ReviewItem, SourceRecord
from golden.merge import absorb, audit
from golden.profiles import max_golden_number, new_profile_row, refresh_profiles
from matching.probabilistic import candidate_pairs
from app.utils import utcnow


def all_of(model) -> list:
    return list(db.session.scalars(select(model)))


def rkey(record) -> tuple[str, str]:
    return (record.source_system, record.source_id)


class UnionFind:
    """Groups records that are linked together (A~B and B~C puts A, B, C in one group)."""

    def __init__(self, items) -> None:
        self._parent = {i: i for i in items}

    def find(self, x):
        while self._parent[x] != x:
            self._parent[x] = self._parent[self._parent[x]]
            x = self._parent[x]
        return x

    def union(self, a, b) -> None:
        self._parent[self.find(a)] = self.find(b)

    def groups(self) -> dict:
        out = defaultdict(list)
        for item in self._parent:
            out[self.find(item)].append(item)
        return out

    def __contains__(self, item) -> bool:
        return item in self._parent


def close_stale_reviews() -> int:
    limit = utcnow() - timedelta(days=current_app.config["REVIEW_AUTO_CLOSE_DAYS"])
    closed = 0
    for item in all_of(ReviewItem):
        if item.status == "pending" and item.created_at < limit:
            item.status, item.decided_at = "closed", utcnow()
            closed += 1
    return closed


# ---- the matching run -----------------------------------------------------------------------
def run_matching(by: str = "system") -> dict:
    cfg = current_app.config
    close_stale_reviews()
    records = sorted(all_of(SourceRecord), key=lambda r: (r.loaded_at, r.source_system, r.source_id))
    links = {(l.source_system, l.source_id): l for l in all_of(IdentityLink)}
    blocked = {k for k, l in links.items() if l.match_rule == "manual_unmerge"}

    uf = UnionFind(rkey(r) for r in records)
    first = {}
    for key, link in links.items():                       # keep existing golden groups together
        if key in uf:
            if link.golden_id in first:
                uf.union(key, first[link.golden_id])
            else:
                first[link.golden_id] = key

    best, review_candidates = {}, []
    for a, b, result, decision in candidate_pairs(
            records, blocked, cfg["NAME_SIM_MIN"],
            cfg["MATCH_AUTO_THRESHOLD"], cfg["MATCH_REVIEW_THRESHOLD"]):
        ka, kb = rkey(a), rkey(b)
        if decision == "auto":
            uf.union(ka, kb)
            for k in (ka, kb):
                if k not in best or result[0] > best[k][0]:
                    best[k] = result
        else:
            review_candidates.append((tuple(sorted((ka, kb))), result[0]))

    seen = {((i.a_system, i.a_id), (i.b_system, i.b_id)) for i in all_of(ReviewItem)}
    queued = 0
    for pair, score in review_candidates:
        if pair in seen or uf.find(pair[0]) == uf.find(pair[1]):
            continue                                        # already queued, or merged another way
        seen.add(pair)
        db.session.add(ReviewItem(a_system=pair[0][0], a_id=pair[0][1], b_system=pair[1][0],
                                  b_id=pair[1][1], score=score, status="pending",
                                  created_at=utcnow()))
        queued += 1

    created = merged = 0
    counter = max_golden_number()
    for keys in uf.groups().values():
        gids = sorted({links[k].golden_id for k in keys if k in links})
        if gids:
            gid = gids[0]
        else:
            counter += 1
            gid = f"G-{counter:04d}"
            created += 1
            new_profile_row(gid)
            audit("create", gid, [f"{s}:{i}" for s, i in keys], by)
        for other in gids[1:]:
            absorb(gid, other, by)
            merged += 1
        for k in keys:
            if k not in links:
                score, rule = best.get(k, (1.0, "seed"))
                link = IdentityLink(source_system=k[0], source_id=k[1], golden_id=gid,
                                    match_rule=rule, score=score, linked_at=utcnow())
                db.session.add(link)
                links[k] = link
    refresh_profiles()
    return {"created": created, "merged": merged, "queued_for_review": queued}


# ---- review queue ---------------------------------------------------------------------------
def pending_reviews() -> list[dict]:
    names = {rkey(r): r.name_norm for r in all_of(SourceRecord)}
    out = []
    for item in all_of(ReviewItem):
        if item.status != "pending":
            continue
        a, b = (item.a_system, item.a_id), (item.b_system, item.b_id)
        out.append({
            "id": item.id, "score": item.score, "status": item.status,
            "a": {"source_system": a[0], "source_id": a[1], "name": names.get(a)},
            "b": {"source_system": b[0], "source_id": b[1], "name": names.get(b)},
            "created_at": item.created_at.isoformat(timespec="seconds"),
        })
    return out


def decide_review(item_id: int, decision: str, by: str = "api") -> dict:
    item = db.session.get(ReviewItem, item_id)
    if item is None:
        raise NotFoundError(f"No review item {item_id}")
    if item.status != "pending":
        raise ConflictError(f"Review item {item_id} was already {item.status}")
    if decision == "accept":
        ga = db.session.get(IdentityLink, (item.a_system, item.a_id)).golden_id
        gb = db.session.get(IdentityLink, (item.b_system, item.b_id)).golden_id
        if ga != gb:
            absorb(min(ga, gb), max(ga, gb), by)
        refresh_profiles()
    item.status = "accepted" if decision == "accept" else "rejected"
    item.decided_at = utcnow()
    return {"id": item.id, "status": item.status}


