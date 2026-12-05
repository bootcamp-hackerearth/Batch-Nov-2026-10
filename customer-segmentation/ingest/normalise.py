import re

def normalise_name(name: str) -> str:
    # Remove unnecessary spaces from name
    return " ".join(name.strip().split())

def normalise_email(email: str) -> str:
    # Standardise an email address as lowercase without spaces btw
    return email.strip().lower()

def normalise_mobile(mobile: str) -> str:
    # Standardise an Indian mobile number

    if not mobile.strip():
        return ""

    digits = re.sub(r"\D", "", mobile)
    # This removes everything that isn't a digit.

    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]

    if len(digits) == 10:
        return "+91" + digits

    if len(digits) == 12 and digits.startswith("91"):
        return "+" + digits

    raise ValueError(f"Invalid Indian mobile number: {mobile}")


def normalise_record(record: dict, source_system: str) -> dict:
    """Standardise a customer source record."""

    source_id = record.get("source_id", "").strip()

    email_verified = (
    record.get("email_verified", "").strip().lower()
    in {"true", "1", "yes"}
    )

    if not source_id:
        raise ValueError("Missing source_id")

    address = record.get("address", "").strip()
    postcode = record.get("postcode", "").strip()
    purchase_pattern = record.get("purchase_pattern", "").strip()

    email_verified = (
    record.get("email_verified", "").strip().lower()
    in {"true", "1", "yes"}
    )

    name = normalise_name(record.get("name", ""))
    email = normalise_email(record.get("email", ""))
    mobile = normalise_mobile(record.get("mobile", ""))

    return {
        "source_system": source_system,
        "source_id": source_id,
        "name": name,
        "name_normalized": name.lower(),
        "email": email,
        "email_verified": email_verified,
        "mobile": mobile,
        "mobile_hash": record.get("mobile_hash", "").strip(),
        "store": record.get("store", "").strip(),
        "account_id": record.get("account_id", "").strip(),
        "member_id": record.get("member_id", "").strip(),
        # "address": address,
        # "postcode": postcode,
        # "purchase_pattern": purchase_pattern
        "address": " ".join(record.get("address", "").strip().lower().split()),
        "postcode": record.get("postcode", "").strip(),
        "purchase_pattern": record.get("purchase_pattern", "").strip().lower(),
    }