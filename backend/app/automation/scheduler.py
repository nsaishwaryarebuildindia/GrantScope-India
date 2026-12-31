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
from app.automation.locks import (
    acquire_distributed_lock,
    is_lock_held,
    release_distributed_lock,
)
from app.automation.runner import run_source_check
from app.core.config import get_settings
from app.core.database import SessionLocal, utcnow
from app.models.automation import AutomationLog, ExtractionJob
from app.models.enums import ExtractionJobStatus, LogLevel
from app.models.source import SourceRegistry

logger = logging.getLogger(__name__)

_lock_guard = threading.Lock()
_active_source_locks: set[UUID] = set()
_SOURCE_LOCK_TTL_SECONDS = 300
_CYCLE_LOCK_TTL_SECONDS = 300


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
        if source_id in _active_source_locks:
            return True
    return is_lock_held(f"source:{source_id}")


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


def recover_stale_running_jobs(
    db: Session,
    *,
    stale_after_minutes: int = 30,
    now: datetime | None = None,
) -> dict[str, object]:
    """Recover ExtractionJob rows stuck in 'processing' after a crash or termination.

    Preserves existing job history (`attempts` untouched) and logs every recovery.
    Idempotent: subsequent runs find zero already-recovered jobs.
    """
    ref = now or utcnow()
    cutoff = ref - timedelta(minutes=max(1, int(stale_after_minutes)))
    stale_jobs = db.scalars(
        select(ExtractionJob).where(
            ExtractionJob.status == ExtractionJobStatus.PROCESSING.value,
            ExtractionJob.started_at.is_not(None),
            ExtractionJob.started_at < cutoff,
        )
    ).all()

    recovered_ids: list[str] = []
    for job in stale_jobs:
        job.status = ExtractionJobStatus.FAILED.value
        job.completed_at = ref
        job.error_message = (
            f"Recovered stale processing job (started {job.started_at.isoformat()}, "
            f"threshold {stale_after_minutes}m)."
        )
        recovered_ids.append(str(job.id))
        db.add(
            AutomationLog(
                module_name="scheduler_recovery",
                level=LogLevel.WARNING.value,
                event_type="stale_job_recovered",
                message=f"Recovered stale processing job {job.id} for {job.target_url}.",
                job_id=job.id,
                opportunity_id=job.opportunity_id,
                details={
                    "previous_status": ExtractionJobStatus.PROCESSING.value,
                    "new_status": ExtractionJobStatus.FAILED.value,
                    "attempts": job.attempts,
                    "stale_after_minutes": stale_after_minutes,
                },
            )
        )

    if recovered_ids:
        db.commit()

    return {
        "recovered_count": len(recovered_ids),
        "recovered_job_ids": recovered_ids,
    }


def run_due_sources_once(db: Session, *, now: datetime | None = None) -> dict[str, object]:
    """Check all active sources whose monitoring interval has elapsed, using distributed locks."""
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
        handle = acquire_distributed_lock(f"source:{source.id}", ttl_seconds=_SOURCE_LOCK_TTL_SECONDS)
        if handle is None or not acquire_source_lock(source.id):
            if handle is not None:
                release_distributed_lock(handle)
            skipped_locked.append(str(source.id))
            continue
        try:
            run_source_check(db, source)
            checked.append(str(source.id))
        finally:
            release_source_lock(source.id)
            release_distributed_lock(handle)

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
    """Execute one distributed-locked scheduler cycle: stale recovery, expiry sweep, due checks."""
    cycle_handle = acquire_distributed_lock("scheduler:cycle", ttl_seconds=_CYCLE_LOCK_TTL_SECONDS)
    if cycle_handle is None:
        return {
            "skipped_lock_busy": True,
            "recovered_count": 0,
            "checked_count": 0,
        }

    try:
        try:
            recovery_summary = recover_stale_running_jobs(db, now=now)
        except Exception as exc:
            logger.error("Stale job recovery failed: %s", type(exc).__name__)
            recovery_summary = {"recovered_count": 0, "error": type(exc).__name__}

        expiry_summary = run_expiry_sweep_safe(db)
        try:
            source_summary = run_due_sources_once(db, now=now)
        except Exception as exc:
            logger.error("Due source monitoring failed: %s", type(exc).__name__)
            source_summary = {"checked_count": 0, "error": type(exc).__name__}
        return {
            "skipped_lock_busy": False,
            "stale_recovery": recovery_summary,
            "expiry_sweep": expiry_summary,
            **source_summary,
        }
    finally:
        release_distributed_lock(cycle_handle)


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
