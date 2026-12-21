from typing import Dict, List, Optional, Tuple

from models import SourceRecord


def deterministic_rule(a: SourceRecord, b: SourceRecord) -> Optional[str]:
    # F-02 / R-02: compare two records.
    # Returns "email", "mobile", or None. Never matches on name alone."""
    if (a.email_verified and b.email_verified
            and a.email_norm is not None and a.email_norm == b.email_norm):
        return "email"
    if a.mobile_norm is not None and a.mobile_norm == b.mobile_norm:
        return "mobile"
    return None


