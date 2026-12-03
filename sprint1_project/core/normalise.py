"""Input cleaning (R-01: mobiles stored in E.164)."""
from __future__ import annotations

import re

from core import config


class Normaliser:
    # age band -> lowest age in that band (dict used as a lookup table)
    AGE_BAND_MIN: dict[str, int] = {"<18": 0, "18-24": 18, "25-34": 25,
                                    "35-44": 35, "45-54": 45, "55+": 55}

    @classmethod
    def mobile(cls, raw, default_cc: str | None = None) -> str | None:
        if not raw:
            return None
        default_cc = default_cc or config.DEFAULT_COUNTRY_CODE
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

    @staticmethod
    def email(raw) -> str | None:
        raw = (raw or "").strip().lower()
        return raw if "@" in raw else None

    @staticmethod
    def name(raw) -> str:
        cleaned = re.sub(r"[^a-z\s]", "", (raw or "").lower())
        return " ".join(cleaned.split())

    @staticmethod
    def age_band(age) -> str:
        """Only the band is kept; the exact age / date of birth is never stored (R-05)."""
        if age in (None, ""):
            return ""
        age = int(age)
        if age < 18: return "<18"
        if age <= 24: return "18-24"
        if age <= 34: return "25-34"
        if age <= 44: return "35-44"
        if age <= 54: return "45-54"
        return "55+"
