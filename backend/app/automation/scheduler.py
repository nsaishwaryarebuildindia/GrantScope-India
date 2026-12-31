"""Recurring source monitoring scheduler with per-source concurrency locking.

Disabled by default (`SCHEDULER_ENABLED=false`) so tests and local development
never trigger outbound HTTP requests unexpectedly.
"""

import logging
import threading
from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.automation.deadline import sweep_expired_opportunities
from app.automation.runner import run_source_check
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models.source import SourceRegistry

logger = logging.getLogger(__name__)

_lock_guard = threading.Lock()
_active_source_locks: set[UUID] = set()


def acquire_source_lock(source_id: UUID) -> bool:
    """Atomically acquire an in-process lock for source_id. Returns False if already running."""
    with _lock_guard:
        if source_id in _active_source_locks:
            return False
        _active_source_locks.add(source_id)
        return True


def release_source_lock(source_id: UUID) -> None:
    with _lock_guard:
        _active_source_locks.discard(source_id)


def is_source_locked(source_id: UUID) -> bool:
    with _lock_guard:
        return source_id in _active_source_locks


def is_source_due(source: SourceRegistry, now: datetime | None = None) -> bool:
    """Return True if an active source has never been checked or its frequency interval elapsed."""
    if not source.is_active:
        return False
    if source.last_checked_at is None:
        return True
    ref = now or datetime.now(timezone.utc)
    last = source.last_checked_at
    if last.tzinfo is None:
        last = last.replace(tzinfo=timezone.utc)
    interval = timedelta(minutes=max(1, source.monitoring_frequency_minutes))
    return (ref - last) >= interval


def run_due_sources_once(db: Session, *, now: datetime | None = None) -> dict[str, object]:
    """Check all active sources whose monitoring interval has elapsed, skipping locked sources."""
    ref = now or datetime.now(timezone.utc)
    sources = db.scalars(
        select(SourceRegistry).where(SourceRegistry.is_active.is_(True))
    ).all()

    checked: list[str] = []
    skipped_locked: list[str] = []
    not_due = 0

    for source in sources:
        if not is_source_due(source, ref):
            not_due += 1
            continue
        if not acquire_source_lock(source.id):
            skipped_locked.append(str(source.id))
            continue
        try:
            run_source_check(db, source)
            checked.append(str(source.id))
        finally:
            release_source_lock(source.id)

    return {
        "checked_count": len(checked),
        "checked_source_ids": checked,
        "skipped_locked_count": len(skipped_locked),
        "not_due_count": not_due,
    }


def run_expiry_sweep_safe(db: Session) -> dict[str, object]:
    """Run the automated expiry sweep without letting exceptions crash the scheduler."""
    try:
        return sweep_expired_opportunities(db)
    except Exception as exc:
        logger.error("Automated expiry sweep failed: %s", type(exc).__name__)
        try:
            db.rollback()
        except Exception:
            pass
        return {"expired_count": 0, "error": type(exc).__name__}


def run_scheduler_cycle(db: Session, *, now: datetime | None = None) -> dict[str, object]:
    """Execute one scheduler cycle: expiry sweep followed by due source checks."""
    expiry_summary = run_expiry_sweep_safe(db)
    try:
        source_summary = run_due_sources_once(db, now=now)
    except Exception as exc:
        logger.error("Due source monitoring failed: %s", type(exc).__name__)
        source_summary = {"checked_count": 0, "error": type(exc).__name__}
    return {
        "expiry_sweep": expiry_summary,
        **source_summary,
    }


class SourceScheduler:
    """Lightweight background daemon thread executing run_scheduler_cycle on an interval."""

    def __init__(self) -> None:
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._last_run_at: datetime | None = None
        self._last_summary: dict[str, object] | None = None

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def status(self) -> dict[str, object]:
        settings = get_settings()
        with _lock_guard:
            locked_count = len(_active_source_locks)
        return {
            "enabled": settings.scheduler_enabled,
            "running": self.is_running,
            "interval_seconds": settings.scheduler_interval_seconds,
            "active_source_locks": locked_count,
            "last_run_at": self._last_run_at.isoformat() if self._last_run_at else None,
            "last_summary": self._last_summary,
        }

    def start(self) -> None:
        settings = get_settings()
        if not settings.scheduler_enabled or self.is_running:
            return
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._loop,
            name="grantscope-source-scheduler",
            daemon=True,
        )
        self._thread.start()
        logger.info("Source scheduler started (interval=%ss).", settings.scheduler_interval_seconds)

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=5)
            self._thread = None

    def _loop(self) -> None:
        settings = get_settings()
        while not self._stop_event.is_set():
            try:
                with SessionLocal() as db:
                    self._last_summary = run_scheduler_cycle(db)
                    self._last_run_at = datetime.now(timezone.utc)
            except Exception as exc:  # pragma: no cover - defensive daemon guard
                logger.error("Scheduler iteration failed: %s", type(exc).__name__)
            self._stop_event.wait(settings.scheduler_interval_seconds)


scheduler = SourceScheduler()
