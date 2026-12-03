"""F-06 Consent manager. History is append-only; the latest row per purpose wins, so a
withdrawal takes effect the next time a segment is evaluated (R-04 allows 24 hours)."""
from __future__ import annotations

from typing import Iterator

from core import config
from core.clock import now
from core.exceptions import NotFoundError, ValidationError
from core.models import Consent
from core.storage import Database


class ConsentManager:
    def __init__(self, db: Database) -> None:
        self._db = db

    def set(self, golden_id: str, purpose: str, granted: bool, source: str = "cli") -> None:
        if purpose not in config.CONSENT_PURPOSES:
            raise ValidationError(f"Unknown purpose: {purpose}")
        if golden_id not in self._db.profiles:
            raise NotFoundError(f"Unknown golden_id: {golden_id}")
        self._db.consents.append(Consent(golden_id, purpose, bool(granted), source, now()))

    def history(self, golden_id: str) -> Iterator[Consent]:
        return (c for c in self._db.consents if c.golden_id == golden_id)

    def current(self, golden_id: str) -> dict[str, bool]:
        flags = {p: False for p in config.CONSENT_PURPOSES}      # default = no consent
        for c in self.history(golden_id):
            flags[c.purpose] = c.granted
        return flags

    def has(self, golden_id: str, purpose: str) -> bool:
        return self.current(golden_id).get(purpose, False)

    def __iter__(self) -> Iterator[Consent]:
        return iter(self._db.consents)

    def __len__(self) -> int:
        return len(self._db.consents)
