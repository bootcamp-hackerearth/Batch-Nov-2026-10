"""Input cleaning (R-01: mobile numbers stored in E.164). Pure functions."""
from __future__ import annotations

import re

AGE_BAND_MIN = {"<18": 0, "18-24": 18, "25-34": 25, "35-44": 35, "45-54": 45, "55+": 55}


def normalise_mobile(raw, default_cc: str = "+91") -> str | None:
    if not raw:
        return None
    cc = default_cc.lstrip("+")
    raw = str(raw).strip()
    digits = re.sub(r"\D", "", raw)
    if not digits:
        return None
    if raw.startswith("+"):
        e164 = "+" + digits
    else:
        if len(digits) == 11 and digits.startswith("0"):
            digits = digits[1:]
        if len(digits) == 10:
            e164 = default_cc + digits
        elif digits.startswith(cc) and len(digits) == len(cc) + 10:
            e164 = "+" + digits
        else:
            return None
    return e164 if 8 <= len(e164) - 1 <= 15 else None


def normalise_email(raw) -> str | None:
    raw = (raw or "").strip().lower()
    return raw if "@" in raw else None


def normalise_name(raw) -> str:
    cleaned = re.sub(r"[^a-z\s]", "", (raw or "").lower())
    return " ".join(cleaned.split())


def age_band(age) -> str | None:
    """Only the band is stored, never the exact age or date of birth (R-05)."""
    if age in (None, ""):
        return None
    age = int(age)
    if age < 18:
        return "<18"
    if age <= 24:
        return "18-24"
    if age <= 34:
        return "25-34"
    if age <= 44:
        return "35-44"
    if age <= 54:
        return "45-54"
    return "55+"
