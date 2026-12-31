"""Bounded exponential-backoff retry policy distinguishing transient vs permanent errors."""

import random
import time
from collections.abc import Callable
from typing import TypeVar

import httpx

from app.automation.security import UnsafeURLError

T = TypeVar("T")

RETRYABLE_HTTP_STATUSES = {429, 500, 502, 503, 504}


def is_transient_error(exc: Exception) -> bool:
    """Return True ONLY for temporary network, timeout, HTTP 429, or 5xx errors.

    Permanent errors (robots.txt denial, invalid/unsafe URLs, disallowed domains,
    and non-429 4xx responses) return False and are never retried.
    """
    if isinstance(exc, UnsafeURLError):
        return False
    if type(exc).__name__ == "RobotsBlockedError":
        return False
    if isinstance(exc, (httpx.TimeoutException, httpx.ConnectError, httpx.NetworkError, httpx.RemoteProtocolError)):
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code in RETRYABLE_HTTP_STATUSES
    return False


def parse_retry_after_seconds(value: str | None, *, max_seconds: float = 15.0) -> float | None:
    """Parse numeric Retry-After seconds header, clamped to [0, max_seconds]."""
    if not value or not value.strip():
        return None
    try:
        secs = float(value.strip())
    except ValueError:
        return None
    if secs < 0:
        return None
    return min(secs, max_seconds)


def compute_backoff_seconds(
    attempt: int,
    *,
    base_seconds: float = 0.5,
    max_seconds: float = 15.0,
    jitter_ratio: float = 0.25,
) -> float:
    """Compute bounded exponential backoff with symmetric jitter for 1-indexed attempt."""
    exp = min(base_seconds * (2 ** max(0, attempt - 1)), max_seconds)
    jitter = exp * jitter_ratio * random.uniform(0.0, 1.0)
    return round(min(exp + jitter, max_seconds), 4)


def execute_with_retry(
    fn: Callable[[], T],
    *,
    max_attempts: int = 3,
    base_seconds: float = 0.5,
    max_seconds: float = 15.0,
    sleep_fn: Callable[[float], None] | None = None,
) -> tuple[T, int, list[str]]:
    """Run fn with bounded retries for transient errors.

    Returns (result, attempts_used, error_history). Re-raises immediately on permanent errors.
    """
    sleeper = sleep_fn or time.sleep
    attempts = 0
    errors: list[str] = []
    safe_max = max(1, int(max_attempts))

    while attempts < safe_max:
        attempts += 1
        try:
            return fn(), attempts, errors
        except Exception as exc:
            errors.append(f"attempt {attempts}: {type(exc).__name__}: {exc}")
            if not is_transient_error(exc) or attempts >= safe_max:
                raise
            delay = compute_backoff_seconds(
                attempts,
                base_seconds=base_seconds,
                max_seconds=max_seconds,
            )
            if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code in {429, 503}:
                retry_after = parse_retry_after_seconds(
                    exc.response.headers.get("retry-after"),
                    max_seconds=max_seconds,
                )
                if retry_after is not None:
                    delay = min(max(delay, retry_after), max_seconds)
            sleeper(delay)

    raise RuntimeError("Retry loop exited unexpectedly.")
