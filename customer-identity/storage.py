"""Context-managed JSON / NDJSON persistence helpers for RET-CP-04 (W3D4)."""

import json
from dataclasses import asdict, is_dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any


def _json_default(obj: Any) -> Any:
    if is_dataclass(obj):
        return asdict(obj)
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    if isinstance(obj, set):
        return sorted(obj)
    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")


def save_json(path: str | Path, data: Any) -> Path:
    """Write Python objects safely to a JSON file using a with context manager."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, default=_json_default)
    return target


def load_json(path: str | Path) -> Any:
    """Read JSON data from disk using a with context manager."""
    target = Path(path)
    with target.open("r", encoding="utf-8") as fh:
        return json.load(fh)