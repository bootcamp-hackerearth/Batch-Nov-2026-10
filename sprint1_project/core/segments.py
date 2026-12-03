"""F-07 Segment builder and F-08 refresh + export."""
from __future__ import annotations

import csv
import json
from abc import ABC, abstractmethod
from dataclasses import fields
from typing import Iterator

from core import config
from core.clock import now
from core.consent import ConsentManager
from core.decorators import timed
from core.exceptions import NotFoundError, StorageError, ValidationError
from core.models import GoldenProfile, Segment
from core.storage import Database

OPS = {
    "=": lambda a, b: a == b, "!=": lambda a, b: a != b,
    ">=": lambda a, b: a >= b, "<=": lambda a, b: a <= b,
    ">": lambda a, b: a > b, "<": lambda a, b: a < b,
}
PROFILE_FIELDS = {f.name for f in fields(GoldenProfile)}


def _parse_value(text: str):
    if text.lower() in ("true", "false"):
        return text.lower() == "true"
    try:
        return float(text)
    except ValueError:
        return text


class Condition(ABC):
    """One rule such as 'total_spend_12m >= 10000'. Subclasses decide where the value comes from."""

    def __init__(self, field: str, op: str, value) -> None:
        if op not in OPS:
            raise ValidationError(f"Operator must be one of: {' '.join(OPS)}")
        self.field, self.op, self.value = field, op, value
        self._validate()

    @abstractmethod
    def _validate(self) -> None: ...

    @abstractmethod
    def evaluate(self, profile: GoldenProfile, consent_flags: dict[str, bool]) -> bool: ...

    def _compare(self, actual) -> bool:
        try:
            return OPS[self.op](actual, self.value)
        except TypeError:
            return False

    def to_dict(self) -> dict:
        return {"field": self.field, "op": self.op, "value": self.value}

    def __str__(self) -> str:
        return f"{self.field} {self.op} {self.value}"

    @classmethod
    def from_dict(cls, d: dict) -> "Condition":
        kind = ConsentCondition if d["field"].startswith("consent.") else FieldCondition
        return kind(d["field"], d["op"], d["value"])

    @classmethod
    def parse(cls, line: str) -> "Condition":
        parts = line.split(maxsplit=2)
        if len(parts) != 3:
            raise ValidationError("Format: field op value   e.g. total_spend_12m >= 10000")
        return cls.from_dict({"field": parts[0], "op": parts[1], "value": _parse_value(parts[2])})


class FieldCondition(Condition):
    def _validate(self) -> None:
        if self.field not in PROFILE_FIELDS:
            raise ValidationError(f"Unknown field '{self.field}'. Use: {', '.join(sorted(PROFILE_FIELDS))}")

    def evaluate(self, profile, consent_flags) -> bool:
        return self._compare(getattr(profile, self.field))


class ConsentCondition(Condition):
    def _validate(self) -> None:
        if self.field.split(".", 1)[1] not in config.CONSENT_PURPOSES:
            raise ValidationError(f"Unknown consent purpose in '{self.field}'")

    def evaluate(self, profile, consent_flags) -> bool:
        return self._compare(consent_flags.get(self.field.split(".", 1)[1], False))


class SegmentService:
    def __init__(self, db: Database, consent: ConsentManager) -> None:
        self._db = db
        self._consent = consent

    def __len__(self) -> int:
        return len(self._db.segments)

    def __iter__(self) -> Iterator[Segment]:
        return iter(self._db.segments.values())

    def get(self, segment_id: str) -> Segment:
        try:
            return self._db.segments[segment_id]
        except KeyError:
            raise NotFoundError(f"Unknown segment: {segment_id}") from None

    def create(self, name: str, conditions: list[Condition], owner: str = "analyst") -> Segment:
        if not name.strip():
            raise ValidationError("Segment needs a name")
        if not conditions:
            raise ValidationError("A segment needs at least one rule")
        seg = Segment(f"S-{len(self._db.segments) + 1:03d}", name.strip(),
                      json.dumps([c.to_dict() for c in conditions]), owner, "", 0)
        self._db.segments[seg.segment_id] = seg
        return seg

    @staticmethod
    def conditions_of(segment: Segment) -> list[Condition]:
        return [Condition.from_dict(d) for d in json.loads(segment.rule_json)]

    def members(self, segment: Segment) -> Iterator[GoldenProfile]:
        """Generator: yields matching profiles. Under-18s never qualify (R-07)."""
        conditions = self.conditions_of(segment)
        for profile in self._db.profiles.values():
            if not profile.marketing_eligible:
                continue
            flags = self._consent.current(profile.golden_id)
            if all(c.evaluate(profile, flags) for c in conditions):
                yield profile

    def refresh(self, segment: Segment) -> int:
        segment.member_count = sum(1 for _ in self.members(segment))
        segment.last_refreshed = now()
        return segment.member_count

    @timed
    def refresh_all(self) -> dict[str, int]:
        """Scheduled daily at 03:00 IST (cron 30 21 * * * UTC): python main.py --refresh"""
        return {s.segment_id: self.refresh(s) for s in self}


class AudienceExporter:
    """R-04 + R-06: only consenting members, and only golden_id + channel leave the system."""

    def __init__(self, consent: ConsentManager, segments: SegmentService) -> None:
        self._consent = consent
        self._segments = segments

    def export(self, segment_id: str, channel: str, out_path: str) -> int:
        if channel not in config.CHANNELS:
            raise ValidationError(f"Channel must be one of {config.CHANNELS}")
        segment = self._segments.get(segment_id)
        purpose = f"marketing_{channel}"
        ids = [p.golden_id for p in self._segments.members(segment)
               if self._consent.has(p.golden_id, purpose)]
        try:
            with open(out_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(["golden_id", "channel"])
                writer.writerows((gid, channel) for gid in ids)
        except OSError as e:
            raise StorageError(f"Cannot write {out_path}: {e}") from e
        return len(ids)
