"""Storage layer: an abstract Storage with JSON-file and in-memory implementations,
a Database that holds the data structures, and a Session context manager."""
from __future__ import annotations

import json
import os
from abc import ABC, abstractmethod
from collections import defaultdict
from dataclasses import asdict

from core.decorators import retry
from core.exceptions import StorageError
from core.models import (Consent, GoldenProfile, IdentityLink, MergeAudit,
                         RecordKey, ReviewItem, Segment, SourceRecord)


class Database:
    """All data in memory, using the right structure for each job."""

    def __init__(self) -> None:
        self.records: dict[RecordKey, SourceRecord] = {}     # fast lookup by key
        self.links: dict[RecordKey, IdentityLink] = {}
        self.profiles: dict[str, GoldenProfile] = {}
        self.consents: list[Consent] = []                    # ordered history
        self.segments: dict[str, Segment] = {}
        self.audit: list[MergeAudit] = []
        self.review_queue: list[ReviewItem] = []
        self.no_merge: set[RecordKey] = set()                # set = fast membership test
        self._counter = 0

    def next_golden_id(self) -> str:
        self._counter += 1
        return f"G-{self._counter:04d}"

    def links_by_golden(self) -> dict[str, list[IdentityLink]]:
        grouped: dict[str, list[IdentityLink]] = defaultdict(list)
        for link in self.links.values():
            grouped[link.golden_id].append(link)
        return grouped

    def __repr__(self) -> str:
        return (f"Database(records={len(self.records)}, profiles={len(self.profiles)}, "
                f"segments={len(self.segments)}, review_queue={len(self.review_queue)})")

    def to_dict(self) -> dict:
        return {
            "records": [asdict(r) for r in self.records.values()],
            "links": [asdict(l) for l in self.links.values()],
            "profiles": [asdict(p) for p in self.profiles.values()],
            "consents": [asdict(c) for c in self.consents],
            "segments": [asdict(s) for s in self.segments.values()],
            "audit": [asdict(a) for a in self.audit],
            "review_queue": [i.to_dict() for i in self.review_queue],
            "no_merge": sorted(str(k) for k in self.no_merge),
            "counter": self._counter,
        }

    @classmethod
    def from_dict(cls, raw: dict) -> "Database":
        db = cls()
        for row in raw.get("records", []):
            rec = SourceRecord(**row)
            db.records[rec.key] = rec
        for row in raw.get("links", []):
            link = IdentityLink(**row)
            db.links[link.key] = link
        for row in raw.get("profiles", []):
            prof = GoldenProfile(**row)
            db.profiles[prof.golden_id] = prof
        db.consents = [Consent(**r) for r in raw.get("consents", [])]
        for row in raw.get("segments", []):
            seg = Segment(**row)
            db.segments[seg.segment_id] = seg
        db.audit = [MergeAudit(**r) for r in raw.get("audit", [])]
        db.review_queue = [ReviewItem.from_dict(r) for r in raw.get("review_queue", [])]
        db.no_merge = {RecordKey.parse(k) for k in raw.get("no_merge", [])}
        db._counter = raw.get("counter", 0)
        return db


class Storage(ABC):
    """Abstraction: business code only knows load() and save()."""

    @abstractmethod
    def read(self) -> dict | None: ...

    @abstractmethod
    def write(self, data: dict) -> None: ...

    def load(self) -> Database:
        raw = self.read()
        return Database.from_dict(raw) if raw else Database()

    def save(self, db: Database) -> None:
        self.write(db.to_dict())


class JsonStorage(Storage):
    def __init__(self, path: str) -> None:
        self._path = path

    @retry(max_attempts=3, exceptions=(OSError,))
    def _read_file(self) -> dict | None:
        if not os.path.exists(self._path):
            return None
        with open(self._path, encoding="utf-8") as f:
            return json.load(f)

    @retry(max_attempts=3, exceptions=(OSError,))
    def _write_file(self, data: dict) -> None:
        folder = os.path.dirname(self._path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        tmp = self._path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, self._path)          # never leaves a half-written file

    def read(self) -> dict | None:
        try:
            return self._read_file()
        except (OSError, json.JSONDecodeError) as e:
            raise StorageError(f"Cannot read {self._path}: {e}") from e

    def write(self, data: dict) -> None:
        try:
            self._write_file(data)
        except OSError as e:
            raise StorageError(f"Cannot write {self._path}: {e}") from e


class MemoryStorage(Storage):
    """Same interface, no files - used by the tests."""

    def __init__(self) -> None:
        self._data: dict | None = None

    def read(self) -> dict | None:
        return json.loads(json.dumps(self._data)) if self._data else None

    def write(self, data: dict) -> None:
        self._data = json.loads(json.dumps(data))


class Session:
    """Context manager: load -> run your code -> save. If an error happens nothing is saved."""

    def __init__(self, storage: Storage) -> None:
        self._storage = storage
        self.db: Database | None = None

    def __enter__(self) -> Database:
        self.db = self._storage.load()
        return self.db

    def __exit__(self, exc_type, exc, tb) -> bool:
        if exc_type is None and self.db is not None:
            self._storage.save(self.db)
        return False                          # never swallow the exception
