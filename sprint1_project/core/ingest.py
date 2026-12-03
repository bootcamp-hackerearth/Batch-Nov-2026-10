"""F-01 Ingest. One adapter class per source; subclasses override only what differs."""
from __future__ import annotations

import json
from abc import ABC, abstractmethod
from typing import Iterator, NamedTuple

from core.clock import now
from core.exceptions import StorageError, ValidationError
from core.models import SourceRecord
from core.normalise import Normaliser
from core.storage import Database


class SourceAdapter(ABC):
    """Base class: turns one raw row into a SourceRecord (template method)."""

    @property
    @abstractmethod
    def system(self) -> str: ...

    @property
    @abstractmethod
    def id_field(self) -> str: ...

    @property
    @abstractmethod
    def mobile_field(self) -> str: ...

    def email_verified(self, row: dict) -> bool:        # default: email is unverified
        return False

    def to_record(self, row: dict) -> SourceRecord:
        source_id = str(row.get(self.id_field, "")).strip()
        if not source_id:
            raise ValidationError(f"{self.system}: row has no {self.id_field}")
        try:
            attrs = {
                "spend": float(row.get("spend", 0) or 0),
                "visits": int(row.get("visits", 0) or 0),
                "category": row.get("category", ""),
                "mobile_verified": bool(row.get("mobile_verified", False)),
                "age_band": Normaliser.age_band(row.get("age")),
            }
        except (TypeError, ValueError) as e:
            raise ValidationError(f"{self.system} {source_id}: bad number ({e})") from e
        return SourceRecord(
            source_system=self.system,
            source_id=source_id,
            mobile_norm=Normaliser.mobile(row.get(self.mobile_field)),
            email_norm=Normaliser.email(row.get("email")),
            email_verified=self.email_verified(row),
            name_norm=Normaliser.name(row.get("name")),
            postcode=str(row.get("postcode", "")).strip(),
            loaded_at=row.get("loaded_at") or now(),
            attrs=attrs,
        )


class PosAdapter(SourceAdapter):
    system, id_field, mobile_field = "pos", "id", "mobile"


class EcommerceAdapter(SourceAdapter):
    system, id_field, mobile_field = "ecommerce", "account_id", "phone"

    def email_verified(self, row: dict) -> bool:        # override: e-commerce tracks verification
        return bool(row.get("email_verified", False))


class LoyaltyAdapter(SourceAdapter):
    system, id_field, mobile_field = "loyalty", "member_id", "mobile"


class IngestResult(NamedTuple):
    loaded: int
    skipped: int


class Ingestor:
    ADAPTERS: dict[str, SourceAdapter] = {a.system: a for a in
                                          (PosAdapter(), EcommerceAdapter(), LoyaltyAdapter())}

    def __init__(self, db: Database) -> None:
        self._db = db
        self.errors: list[str] = []

    @staticmethod
    def read_file(path: str) -> dict:
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, json.JSONDecodeError) as e:
            raise StorageError(f"Could not read {path}: {e}") from e

    def iter_records(self, data: dict) -> Iterator[SourceRecord]:
        """Generator: yields good records one at a time, collects the bad ones."""
        for system, rows in data.items():
            adapter = self.ADAPTERS.get(system)
            if adapter is None:
                self.errors.extend(f"unknown source '{system}'" for _ in rows)
                continue
            for row in rows:
                try:
                    yield adapter.to_record(row)
                except ValidationError as e:
                    self.errors.append(str(e))

    def run(self, data: dict) -> IngestResult:
        self.errors = []
        loaded = 0
        for rec in self.iter_records(data):
            self._db.records[rec.key] = rec              # upsert by key
            loaded += 1
        return IngestResult(loaded, len(self.errors))
