"""Configurable sliding-window rate limiter supporting Redis Cloud (TLS) and in-memory dev mode.

Modes (`RATE_LIMIT_BACKEND`):
- `memory`: Single-instance sliding window (default for local development & tests).
- `redis`: Genuine Redis-backed atomic sorted-set sliding window (supports `redis://` and TLS `rediss://`).
  Never silently falls back to in-memory storage: raises 503 if `REDIS_URL` is missing or Redis is unreachable.
- `disabled`: Explicit opt-out for local debugging only.
"""

import logging
import threading
import time
from collections import defaultdict, deque
from uuid import uuid4

import redis
from fastapi import HTTPException, Request, status

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_lock = threading.Lock()
_buckets: dict[str, deque[float]] = defaultdict(deque)
_redis_client: redis.Redis | None = None
_redis_client_url: str | None = None


def get_client_ip(request: Request) -> str:
    """Resolve client IP, trusting X-Forwarded-For only when TRUST_PROXY_HEADERS=true."""
    settings = get_settings()
    if settings.trust_proxy_headers:
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def get_redis_client() -> redis.Redis:
    """Return a cached Redis client supporting both redis:// and TLS rediss:// URLs."""
    global _redis_client, _redis_client_url
    url = get_settings().redis_url.strip()
    if not url:
        raise RuntimeError(
            "REDIS_URL is not configured. Set REDIS_URL or switch RATE_LIMIT_BACKEND=memory."
        )
    if _redis_client is None or _redis_client_url != url:
        _redis_client = redis.Redis.from_url(
            url,
            decode_responses=True,
            socket_connect_timeout=5,
            socket_timeout=5,
            health_check_interval=30,
        )
        _redis_client_url = url
    return _redis_client


def reset_redis_client() -> None:
    """Clear cached Redis client (used by automated tests)."""
    global _redis_client, _redis_client_url
    _redis_client = None
    _redis_client_url = None


def _check_redis_rate_limit(key: str, max_requests: int, window_seconds: int) -> None:
    """Atomic sorted-set sliding window in Redis. Fails closed (503) on outage — no memory fallback."""
    try:
        client = get_redis_client()
        now = time.time()
        cutoff = now - window_seconds
        member = f"{now}:{uuid4().hex}"
        redis_key = f"grantscope:rl:{key}"

        pipe = client.pipeline(transaction=True)
        pipe.zremrangebyscore(redis_key, 0, cutoff)
        pipe.zcard(redis_key)
        pipe.zadd(redis_key, {member: now})
        pipe.expire(redis_key, window_seconds + 5)
        results = pipe.execute()
        current_count = int(results[1])
    except RuntimeError as exc:
        logger.error("Redis rate limiter misconfigured.")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except redis.RedisError as exc:
        # Never log REDIS_URL or credentials.
        logger.error("Redis rate limiter unavailable (%s).", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Rate-limiting service is temporarily unavailable.",
        ) from exc

    if current_count >= max_requests:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Please wait a moment and try again.",
        )


def _check_memory_rate_limit(key: str, max_requests: int, window_seconds: int) -> None:
    now = time.monotonic()
    cutoff = now - window_seconds
    with _lock:
        q = _buckets[key]
        while q and q[0] <= cutoff:
            q.popleft()
        if len(q) >= max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Please wait a moment and try again.",
            )
        q.append(now)


def check_rate_limit(
    request: Request,
    *,
    scope: str,
    max_requests: int = 5,
    window_seconds: int = 60,
) -> None:
    """Enforce per-client-IP sliding window limit for the given endpoint scope."""
    backend = get_settings().rate_limit_backend.strip().lower()
    if backend == "disabled":
        return

    key = f"{scope}:{get_client_ip(request)}"
    if backend == "redis":
        _check_redis_rate_limit(key, max_requests, window_seconds)
        return
    if backend == "memory":
        _check_memory_rate_limit(key, max_requests, window_seconds)
        return

    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail=f"Unsupported RATE_LIMIT_BACKEND: '{backend}'.",
    )


def reset_rate_limits() -> None:
    """Clear in-memory rate-limit buckets (used by automated tests)."""
    with _lock:
        _buckets.clear()
