"""Reusable decorators (closures that wrap a function)."""
from __future__ import annotations

import functools
import time
from collections import defaultdict
from typing import Callable

TIMINGS: dict[str, list[float]] = defaultdict(list)   # function name -> durations in ms


def timed(func: Callable) -> Callable:
    """Record how long each call takes."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        start = time.perf_counter()
        try:
            return func(*args, **kwargs)
        finally:
            TIMINGS[func.__qualname__].append((time.perf_counter() - start) * 1000)
    return wrapper


def retry(max_attempts: int = 3, exceptions: tuple = (OSError,), delay: float = 0.1) -> Callable:
    """Retry a flaky operation (e.g. file I/O) before giving up."""
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(1, max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions:
                    if attempt == max_attempts:
                        raise
                    time.sleep(delay)
        return wrapper
    return decorator
