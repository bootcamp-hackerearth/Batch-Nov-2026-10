from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))


def now_ist() -> datetime:
    """Current India time as a naive datetime, seconds only (stored that way in MySQL)."""
    return datetime.now(IST).replace(tzinfo=None, microsecond=0)