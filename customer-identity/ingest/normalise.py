import json
import re
from datetime import date, datetime
from typing import Iterable, List, Optional, Tuple

import config
from models import SourceRecord

# Which key in each source's rows holds which value !!!
SOURCE_FIELDS = {
    "pos":     {"id": "id",        "mobile": "mobile", "email": "email", "name": "name"},
    "ecom":    {"id": "account_id", "mobile": "phone",  "email": "email", "name": "name"},
    "loyalty": {"id": "member_id", "mobile": "mobile", "email": None, "name": None},
}


class InvalidMobileError(ValueError):
    """R-01: a mobile number was given but it is not a valid E.164 number."""


def normalise_mobile(raw) -> Optional[str]:
    # R-01: E.164. Indian numbers without a country code get +91.
    # Returns None if no number was given (None or blank).
    # Raises InvalidMobileError if a number was given but is not valid.
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None

    digits = re.sub(r"\D", "", text)          # keep digits only
    if text.startswith("+"):
        if 10 <= len(digits) <= 15:
            return "+" + digits
        raise InvalidMobileError(f"invalid mobile {raw!r} (R-01)")

    digits = digits.lstrip("0")               # drop leading 0 like 098765...
    if len(digits) == 10:
        return config.DEFAULT_COUNTRY_CODE + digits
    if len(digits) == 12 and digits.startswith("91"):
        return "+" + digits
    raise InvalidMobileError(f"invalid mobile {raw!r} (R-01)")


def normalise_email(raw) -> Optional[str]:
    # """Lower case and trimmed."""
    if raw is None:
        return None
    text = str(raw).strip().lower()
    return text if "@" in text else None


def normalise_name(raw) -> Optional[str]:
    # """Upper case, punctuation removed, extra spaces collapsed."""
    if raw is None:
        return None
    text = re.sub(r"[^\w\s]", "", str(raw).upper())
    text = " ".join(text.split())
    return text or None


def load_records(
    source: str, rows: Iterable[dict], loaded_at: datetime
) -> Tuple[List[SourceRecord], List[dict]]:
    # F-01: turn raw rows from one source into SourceRecord objects.
    # Returns (records, rejected).
    if source not in SOURCE_FIELDS:
        raise ValueError(f"unknown source: {source}")   # API: 400
    fields = SOURCE_FIELDS[source]

    records, rejected = [], []
    for row in rows:
        source_id = str(row.get(fields["id"]) or "").strip()
        if not source_id:
            rejected.append({"source_id": None, "reason": "missing id"})
            continue

        raw_mobile = row.get(fields["mobile"]) if fields["mobile"] else None
        try:
            mobile = normalise_mobile(raw_mobile)
        except InvalidMobileError:
            rejected.append({"source_id": source_id, "reason": "invalid mobile"})
            continue

        email = normalise_email(row.get(fields["email"])) if fields["email"] else None
        name = normalise_name(row.get(fields["name"])) if fields["name"] else None
        address_line = str(row.get("address_line") or "").strip() or None
        raw_dob = row.get("date_of_birth")
        date_of_birth = None
        if raw_dob not in (None, ""):
            try:
                date_of_birth = date.fromisoformat(str(raw_dob).strip())
            except ValueError:
                date_of_birth = None
            if date_of_birth is None or date_of_birth > loaded_at.date():
                rejected.append({"source_id": source_id, "reason": "invalid date_of_birth"})
                continue


        records.append(SourceRecord(
            source_system=source,
            source_id=source_id,
            mobile_norm=mobile,
            email_norm=email,
            email_verified=(email is not None and row.get("email_verified") is True),
            name_norm=name,
            postcode=row.get("postcode"),
            loaded_at=loaded_at,
            address_line=address_line,
            date_of_birth=date_of_birth,
        ))
    return records, rejected


# def read_ndjson(path: str) -> List[dict]:
#     # """Read a file with one JSON record per line (the API will send NDJSON)."""
#     with open(path, encoding="utf-8") as f:
#         return [json.loads(line) for line in f if line.strip()]