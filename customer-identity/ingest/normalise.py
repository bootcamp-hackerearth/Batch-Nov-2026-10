"""Customer record ingestion and normalisation (F-01, R-01) for RET-CP-04."""

import sys
from functools import wraps
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator

_PROJECT_DIR = Path(__file__).resolve().parent.parent
if str(_PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(_PROJECT_DIR))

from config import DEFAULT_COUNTRY_CODE
from models import SourceRecord, clean_name


def log_ingest(func: Callable[..., Any]) -> Callable[..., Any]:
    """Decorator that prints source and loaded/rejected counts for batch ingestion."""

    @wraps(func)
    def wrapper(source: str, rows: list[dict[str, Any]], *args: Any, **kwargs: Any) -> Any:
        loaded, rejected = func(source, rows, *args, **kwargs)
        print(f"[ingest:{source}] loaded={len(loaded)}, rejected={len(rejected)}")
        return loaded, rejected

    return wrapper


def normalise_mobile(
    raw_mobile: str | None,
    default_country_code: str = DEFAULT_COUNTRY_CODE,
) -> str | None:
    """Normalise mobile number to E.164 (+91 for India); reject < 10 digits (R-01, T-01)."""
    if raw_mobile is None:
        return None

    cleaned = raw_mobile.strip()
    if not cleaned:
        return None

    has_plus = cleaned.startswith("+")
    digits = "".join(ch for ch in cleaned if ch.isdigit())

    if len(digits) < 10:
        raise ValueError(f"Mobile number has fewer than 10 digits: {raw_mobile!r}")

    if has_plus:
        return f"+{digits}"

    # Handle Indian local leading 0 (e.g. '098765 43210' -> '+919876543210', T-01)
    if len(digits) == 11 and digits.startswith("0"):
        return f"{default_country_code}{digits[1:]}"

    # Handle 12-digit Indian number already prefixed with 91
    if len(digits) == 12 and digits.startswith("91"):
        return f"+{digits}"

    if len(digits) == 10:
        return f"{default_country_code}{digits}"

    raise ValueError(f"Unsupported mobile number format: {raw_mobile!r}")


def normalise_email(raw_email: str | None) -> str | None:
    """Normalise email to trimmed lowercase, or None if blank."""
    if raw_email is None:
        return None
    cleaned = raw_email.strip().lower()
    return cleaned or None


def ingest_record(source: str, raw: dict[str, Any]) -> SourceRecord:
    """Convert one raw record from pos, ecom, or loyalty into a SourceRecord (F-01)."""
    source_norm = source.strip().lower()

    if source_norm == "pos":
        # POS fields: mobile, email, name, store (+ source_id)
        source_id = str(raw.get("source_id") or raw.get("txn_id") or "").strip()
        raw_mobile = raw.get("mobile")
        raw_email = raw.get("email")
        raw_name = raw.get("name", "")
        email_verified = bool(raw.get("email_verified", False))
        postcode = str(raw.get("postcode") or raw.get("store") or "").strip()

    elif source_norm == "ecom":
        # E-commerce fields: email, phone, name, account id
        source_id = str(raw.get("account_id") or raw.get("source_id") or "").strip()
        raw_mobile = raw.get("phone") or raw.get("mobile")
        raw_email = raw.get("email")
        raw_name = raw.get("name", "")
        email_verified = bool(raw.get("email_verified", False))
        postcode = str(raw.get("postcode") or "").strip()

    elif source_norm == "loyalty":
        # Loyalty fields: member id, mobile hash (optional raw mobile if present)
        source_id = str(raw.get("member_id") or raw.get("source_id") or "").strip()
        if not str(raw.get("mobile_hash") or raw.get("mobile") or "").strip():
            raise ValueError("loyalty record requires mobile_hash or mobile")
        raw_mobile = raw.get("mobile")
        raw_email = raw.get("email")
        raw_name = raw.get("name", "")
        email_verified = bool(raw.get("email_verified", False))
        postcode = str(raw.get("postcode") or "").strip()

    else:
        raise ValueError(f"Unknown source: {source!r}")

    return SourceRecord(
        source_system=source_norm,
        source_id=source_id,
        mobile_norm=normalise_mobile(raw_mobile),
        email_norm=normalise_email(raw_email),
        email_verified=email_verified,
        name_norm=clean_name(raw_name),
        postcode=postcode,
    )


@log_ingest
def ingest_batch(
    source: str,
    rows: list[dict[str, Any]],
) -> tuple[list[SourceRecord], list[dict[str, Any]]]:
    """Ingest a list of raw records for a source, returning (loaded, rejected)."""
    loaded: list[SourceRecord] = []
    rejected: list[dict[str, Any]] = []

    for idx, row in enumerate(rows):
        try:
            loaded.append(ingest_record(source, row))
        except ValueError as exc:
            rejected.append({"index": idx, "row": row, "reason": str(exc)})

    return loaded, rejected


def iter_ingest_records(
    source: str,
    rows: Iterable[dict[str, Any]],
) -> Iterator[SourceRecord]:
    """Generator that yields valid normalised SourceRecords lazily from an iterable."""
    for row in rows:
        try:
            yield ingest_record(source, row)
        except ValueError:
            continue