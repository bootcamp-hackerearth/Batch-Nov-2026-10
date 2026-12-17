from datetime import datetime, timezone


def utcnow() -> datetime:
    """Naive UTC time, the same kind MySQL DATETIME stores."""
    return datetime.now(timezone.utc).replace(tzinfo=None)
