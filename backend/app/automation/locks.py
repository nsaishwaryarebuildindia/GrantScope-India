"""Distributed locking using Redis SET NX EX with Lua ownership-checked release.

- `redis` mode (`RATE_LIMIT_BACKEND=redis`): uses atomic `SET key token NX EX ttl`
  and a Lua compare-and-delete script so one process can NEVER release another
  process's lock. Fails closed (returns None) if Redis is unavailable so no
  unsafe duplicate job execution occurs.
- `memory` mode (`RATE_LIMIT_BACKEND=memory`): thread-safe TTL + token-verified
  in-memory lock table for local development and isolated pytest runs.
"""

import logging
import threading
import time
from dataclasses import dataclass
from uuid import uuid4

import redis

from app.core.config import get_settings
from app.core.rate_limit import get_redis_client

logger = logging.getLogger(__name__)

_KEY_PREFIX = "grantscope:lock:"
_RELEASE_LUA = """
if redis.call("get", KEYS[1]) == ARGV[1] then
    return redis.call("del", KEYS[1])
else
    return 0
end
"""

_mem_guard = threading.Lock()
_mem_locks: dict[str, tuple[str, float]] = {}


@dataclass(frozen=True, slots=True)
class LockHandle:
    """Opaque ownership token required to safely release an acquired lock."""

    name: str
    token: str
    backend: str


def acquire_distributed_lock(
    name: str,
    *,
    ttl_seconds: int = 300,
) -> LockHandle | None:
    """Attempt to acquire a named lock with expiration. Returns None if busy or Redis down."""
    token = uuid4().hex
    ttl = max(1, int(ttl_seconds))
    backend = get_settings().rate_limit_backend.strip().lower()

    if backend == "redis":
        try:
            client = get_redis_client()
            ok = client.set(f"{_KEY_PREFIX}{name}", token, nx=True, ex=ttl)
            if ok:
                return LockHandle(name=name, token=token, backend="redis")
            return None
        except (RuntimeError, redis.RedisError) as exc:
            # Fail closed: never allow unsafe duplicate execution during Redis outage.
            logger.error("Distributed lock acquisition failed (%s).", type(exc).__name__)
            return None

    now = time.monotonic()
    with _mem_guard:
        existing = _mem_locks.get(name)
        if existing is not None:
            _existing_token, expires_at = existing
            if expires_at > now:
                return None
        _mem_locks[name] = (token, now + ttl)
        return LockHandle(name=name, token=token, backend="memory")


def release_distributed_lock(handle: LockHandle | None) -> bool:
    """Release a lock ONLY if the caller still owns it (matching token)."""
    if handle is None:
        return False

    if handle.backend == "redis":
        try:
            client = get_redis_client()
            deleted = client.eval(_RELEASE_LUA, 1, f"{_KEY_PREFIX}{handle.name}", handle.token)
            return bool(deleted)
        except (RuntimeError, redis.RedisError) as exc:
            logger.error("Distributed lock release failed (%s).", type(exc).__name__)
            return False

    with _mem_guard:
        existing = _mem_locks.get(handle.name)
        if existing is None:
            return False
        existing_token, _expires_at = existing
        if existing_token != handle.token:
            return False
        _mem_locks.pop(handle.name, None)
        return True


def is_lock_held(name: str) -> bool:
    """Check whether a lock currently exists (non-expired)."""
    backend = get_settings().rate_limit_backend.strip().lower()
    if backend == "redis":
        try:
            client = get_redis_client()
            return bool(client.exists(f"{_KEY_PREFIX}{name}"))
        except (RuntimeError, redis.RedisError):
            return False

    now = time.monotonic()
    with _mem_guard:
        existing = _mem_locks.get(name)
        if existing is None:
            return False
        if existing[1] <= now:
            _mem_locks.pop(name, None)
            return False
        return True


def reset_memory_locks() -> None:
    """Clear in-memory lock table (used by automated tests)."""
    with _mem_guard:
        _mem_locks.clear()
