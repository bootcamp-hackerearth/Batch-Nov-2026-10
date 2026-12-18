import re

ALLOWED_SOURCES = ("pos", "ecom", "loyalty")


def normalise_mobile(raw, default_country_code="+91"):
    # blank means "no mobile", which is fine
    if raw is None:
        return None
    text = str(raw).strip()
    if text == "":
        return None

    has_plus = text.startswith("+")
    digits = re.sub(r"\D", "", text)          # keep only the digits

    # case 1: already has a country code, like +91 98765-43210
    if has_plus:
        if not 10 <= len(digits) <= 15:
            raise ValueError("mobile number length is not valid")
        return "+" + digits

    # case 2: no plus. remove leading zeros ('098765 43210' -> '9876543210')
    digits = digits.lstrip("0")
    if len(digits) < 10:
        raise ValueError("mobile number has fewer than 10 digits")

    country_digits = default_country_code.lstrip("+")      # '91'
    if len(digits) == 10:
        return default_country_code + digits               # add +91
    if len(digits) == 10 + len(country_digits) and digits.startswith(country_digits):
        return "+" + digits                                # 919876543210 -> +919876543210

    raise ValueError("cannot work out the country code of this mobile number")


def normalise_email(raw):
    if raw is None:
        return None
    text = str(raw).strip().lower()
    if text == "":
        return None
    # very simple shape check: something@something.something
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", text):
        raise ValueError("email is not valid")
    if len(text) > 255:
        raise ValueError("email is too long")
    return text


def normalise_name(raw):
    # upper case, punctuation removed, extra spaces squeezed
    if raw is None:
        return None
    text = re.sub(r"[^\w\s]", "", str(raw))
    text = " ".join(text.upper().split())
    if text == "":
        return None
    if len(text) > 150:
        raise ValueError("name is longer than 150 characters")
    return text


def normalise_postcode(raw):
    if raw is None:
        return None
    text = "".join(str(raw).split()).upper()     # remove all spaces
    if text == "":
        return None
    if len(text) > 10:
        raise ValueError("postcode is longer than 10 characters")
    return text


def _first_value(raw, *keys):
    # the three sources call the same thing by different names
    # (ecom 'phone' = pos 'mobile', ecom 'account_id' = loyalty 'member_id' = 'source_id')
    for key in keys:
        if raw.get(key) is not None:
            return raw[key]
    return None


def clean_record(source, raw, default_country_code="+91"):
    # turns one raw line into a dict that matches the source_record columns
    if not isinstance(raw, dict):
        raise ValueError("line must be a JSON object")

    source_id = _first_value(raw, "source_id", "account_id", "member_id")
    if source_id is None or str(source_id).strip() == "":
        raise ValueError("source_id is required")
    source_id = str(source_id).strip()
    if len(source_id) > 100:
        raise ValueError("source_id is longer than 100 characters")

    email_verified = raw.get("email_verified", False)
    if not isinstance(email_verified, bool):
        raise ValueError("email_verified must be true or false")

    email = normalise_email(raw.get("email"))

    return {
        "source_system": source,
        "source_id": source_id,
        "mobile_norm": normalise_mobile(_first_value(raw, "mobile", "phone"), default_country_code),
        "email_norm": email,
        # a missing email can't be "verified"
        "email_verified": email_verified and email is not None,
        "name_norm": normalise_name(raw.get("name")),
        "postcode": normalise_postcode(raw.get("postcode")),
    }



# note: "washing" the data (F-01, R-01)
# Each function returns the clean value, or raises ValueError with a message
# that ends up in the "reasons" list of the ingest response