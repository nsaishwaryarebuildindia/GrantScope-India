"""Single-use, admin-bound OAuth 2.0 CSRF state store.

- `redis` mode (`RATE_LIMIT_BACKEND=redis`): uses Redis `SET EX` (600s TTL) and
  atomic `GETDEL` so a state token cannot be replayed under concurrent requests.
  Fails closed with OAuthStateError if Redis is unavailable (no silent fallback).
- `memory` mode (`RATE_LIMIT_BACKEND=memory`): thread-safe TTL dictionary for
  local development and isolated unit tests.
"""

import secrets
import threading
import time
from uuid import UUID

import redis

from app.core.config import get_settings
from app.core.rate_limit import get_redis_client

STATE_TTL_SECONDS = 600
_KEY_PREFIX = "grantscope:oauth:linkedin:state:"

_mem_lock = threading.Lock()
_mem_states: dict[str, tuple[str, float]] = {}


class OAuthStateError(RuntimeError):
    """Raised when an OAuth state token is missing, invalid, expired, reused, or mismatched."""


def issue_oauth_state(
    admin_id: UUID,
    *,
    ttl_seconds: int = STATE_TTL_SECONDS,
) -> str:
    """Generate a CSPRNG state token bound to admin_id with a finite TTL."""
    state = secrets.token_urlsafe(32)
    admin_str = str(admin_id)
    backend = get_settings().rate_limit_backend.strip().lower()

    if backend == "redis":
        try:
            client = get_redis_client()
            client.set(f"{_KEY_PREFIX}{state}", admin_str, ex=ttl_seconds)
            return state
        except (RuntimeError, redis.RedisError) as exc:
            raise OAuthStateError("OAuth state store is temporarily unavailable.") from exc

    # Thread-safe in-memory TTL store for local dev & pytest.
    expires_at = time.monotonic() + ttl_seconds
    with _mem_lock:
        _purge_expired_locked()
        _mem_states[state] = (admin_str, expires_at)
    return state


def consume_oauth_state(state: str, admin_id: UUID) -> None:
    """Atomically consume a single-use state token and verify it belongs to admin_id."""
    clean = (state or "").strip()
    if not clean or len(clean) < 16:
        raise OAuthStateError("Invalid OAuth state parameter.")

    backend = get_settings().rate_limit_backend.strip().lower()
    stored_admin: str | None = None

    if backend == "redis":
        try:
            client = get_redis_client()
            stored_admin = client.getdel(f"{_KEY_PREFIX}{clean}")
        except (RuntimeError, redis.RedisError) as exc:
            raise OAuthStateError("OAuth state store is temporarily unavailable.") from exc
    else:
        now = time.monotonic()
        with _mem_lock:
            _purge_expired_locked(now)
            entry = _mem_states.pop(clean, None)
            if entry is not None:
                candidate_admin, expires_at = entry
                if expires_at > now:
                    stored_admin = candidate_admin

    if stored_admin is None:
        raise OAuthStateError("OAuth state is invalid, expired, or has already been used.")
    if stored_admin != str(admin_id):
        raise OAuthStateError("OAuth state does not match the initiating administrator.")


def _purge_expired_locked(now: float | None = None) -> None:
    ref = now if now is not None else time.monotonic()
    expired = [k for k, (_admin, exp) in _mem_states.items() if exp <= ref]
    for k in expired:
        _mem_states.pop(k, None)


def reset_memory_oauth_states() -> None:
    """Clear in-memory OAuth state tokens (used by automated tests)."""
    with _mem_lock:
        _mem_states.clear()
