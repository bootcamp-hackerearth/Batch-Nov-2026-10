"""Deterministic identity matching rules."""


def deterministic_match(a, b):
    """Match verified email on both sides or equal normalized mobile; never name alone."""
    if a.email_norm and a.email_norm == b.email_norm and a.email_verified and b.email_verified:
        return (1.0, "verified_email")
    if a.mobile_norm and a.mobile_norm == b.mobile_norm:
        return (1.0, "mobile")
    return None
