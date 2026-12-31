"""Focused tests for distributed scheduler locking, bounded retries, and stale job recovery."""

from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import httpx
import pytest
import redis
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.automation.locks import (
    LockHandle,
    acquire_distributed_lock,
    is_lock_held,
    release_distributed_lock,
    reset_memory_locks,
)
from app.automation.retry import (
    compute_backoff_seconds,
    execute_with_retry,
    is_transient_error,
)
from app.automation.runner import RobotsBlockedError
from app.automation.scheduler import (
    recover_stale_running_jobs,
    run_due_sources_once,
    run_scheduler_cycle,
)
from app.automation.security import UnsafeURLError
from app.models.automation import AutomationLog, ExtractionJob
from app.models.enums import ExtractionJobStatus, ExtractionJobType
from app.models.source import SourceRegistry


def test_memory_distributed_lock_concurrency_ownership_and_expiry() -> None:
    reset_memory_locks()

    h1 = acquire_distributed_lock("job:alpha", ttl_seconds=60)
    assert h1 is not None
    assert is_lock_held("job:alpha") is True

    # Second concurrent caller cannot acquire the same lock.
    h2 = acquire_distributed_lock("job:alpha", ttl_seconds=60)
    assert h2 is None

    # Another process with a forged/different token CANNOT release h1's lock.
    forged = LockHandle(name="job:alpha", token="wrong-owner-token", backend="memory")
    assert release_distributed_lock(forged) is False
    assert is_lock_held("job:alpha") is True

    # Owner releases cleanly.
    assert release_distributed_lock(h1) is True
    assert is_lock_held("job:alpha") is False


def test_redis_distributed_lock_set_nx_ex_lua_release_and_fail_closed() -> None:
    fake_redis = MagicMock()
    fake_redis.set.return_value = True
    fake_redis.eval.return_value = 1

    with (
        patch("app.automation.locks.get_settings") as mock_settings,
        patch("app.automation.locks.get_redis_client", return_value=fake_redis),
    ):
        mock_settings.return_value.rate_limit_backend = "redis"

        handle = acquire_distributed_lock("scheduler:cycle", ttl_seconds=300)
        assert handle is not None
        fake_redis.set.assert_called_once()
        _, kwargs = fake_redis.set.call_args
        assert kwargs["nx"] is True
        assert kwargs["ex"] == 300

        # Release uses Lua ownership script.
        assert release_distributed_lock(handle) is True
        fake_redis.eval.assert_called_once()

        # Redis outage fails closed -> returns None (no unsafe duplicate execution).
        fake_redis.set.side_effect = redis.ConnectionError("redis down")
        assert acquire_distributed_lock("scheduler:cycle", ttl_seconds=300) is None


def test_scheduler_cycle_skips_safely_when_lock_unavailable(db_session: Session) -> None:
    with (
        patch("app.automation.scheduler.acquire_distributed_lock", return_value=None),
        patch("app.automation.scheduler.run_due_sources_once") as mock_due,
    ):
        res = run_scheduler_cycle(db_session)
        assert res["skipped_lock_busy"] is True
        mock_due.assert_not_called()


def test_retry_classifies_transient_vs_permanent_and_applies_backoff() -> None:
    req = httpx.Request("GET", "https://example.org/")
    resp_429 = httpx.Response(429, request=req)
    resp_503 = httpx.Response(503, request=req)
    resp_404 = httpx.Response(404, request=req)

    # Transient
    assert is_transient_error(httpx.TimeoutException("timeout")) is True
    assert is_transient_error(httpx.ConnectError("conn err")) is True
    assert is_transient_error(httpx.HTTPStatusError("429", request=req, response=resp_429)) is True
    assert is_transient_error(httpx.HTTPStatusError("503", request=req, response=resp_503)) is True

    # Permanent (must NEVER retry)
    assert is_transient_error(RobotsBlockedError("blocked")) is False
    assert is_transient_error(UnsafeURLError("ssrf")) is False
    assert is_transient_error(httpx.HTTPStatusError("404", request=req, response=resp_404)) is False

    # Backoff grows exponentially and stays capped
    d1 = compute_backoff_seconds(1, base_seconds=0.5, max_seconds=5.0, jitter_ratio=0.0)
    d2 = compute_backoff_seconds(2, base_seconds=0.5, max_seconds=5.0, jitter_ratio=0.0)
    d5 = compute_backoff_seconds(5, base_seconds=0.5, max_seconds=5.0, jitter_ratio=0.0)
    assert d1 == 0.5
    assert d2 == 1.0
    assert d5 == 5.0

    # Transient error retries and succeeds on attempt 3
    calls = {"n": 0}
    sleeps: list[float] = []

    def flaky() -> str:
        calls["n"] += 1
        if calls["n"] < 3:
            raise httpx.TimeoutException("temporary timeout")
        return "ok"

    result, attempts, errs = execute_with_retry(
        flaky, max_attempts=3, base_seconds=0.1, sleep_fn=sleeps.append
    )
    assert result == "ok"
    assert attempts == 3
    assert len(errs) == 2
    assert len(sleeps) == 2

    # Permanent error aborts immediately on attempt 1 (zero retries)
    perm_calls = {"n": 0}

    def permanent() -> str:
        perm_calls["n"] += 1
        raise RobotsBlockedError("disallowed")

    with pytest.raises(RobotsBlockedError):
        execute_with_retry(permanent, max_attempts=3, sleep_fn=sleeps.append)
    assert perm_calls["n"] == 1


def test_stale_running_job_recovery_is_idempotent_and_preserves_history(
    db_session: Session,
) -> None:
    now = datetime.now(timezone.utc)
    stale = ExtractionJob(
        target_url="https://official.example.gov.in/stale-job",
        job_type=ExtractionJobType.HTML.value,
        status=ExtractionJobStatus.PROCESSING.value,
        attempts=2,
        max_attempts=3,
        started_at=now - timedelta(minutes=45),
    )
    recent = ExtractionJob(
        target_url="https://official.example.gov.in/recent-job",
        job_type=ExtractionJobType.HTML.value,
        status=ExtractionJobStatus.PROCESSING.value,
        attempts=1,
        max_attempts=3,
        started_at=now - timedelta(minutes=5),
    )
    db_session.add_all([stale, recent])
    db_session.commit()

    res = recover_stale_running_jobs(db_session, stale_after_minutes=30, now=now)
    assert res["recovered_count"] == 1
    assert res["recovered_job_ids"] == [str(stale.id)]

    db_session.refresh(stale)
    db_session.refresh(recent)
    assert stale.status == ExtractionJobStatus.FAILED.value
    assert stale.attempts == 2  # History preserved
    assert stale.completed_at is not None
    assert recent.status == ExtractionJobStatus.PROCESSING.value

    log = db_session.scalar(
        select(AutomationLog).where(
            AutomationLog.module_name == "scheduler_recovery",
            AutomationLog.event_type == "stale_job_recovered",
        )
    )
    assert log is not None
    assert log.job_id == stale.id

    # Idempotent repeat run
    res2 = recover_stale_running_jobs(db_session, stale_after_minutes=30, now=now)
    assert res2["recovered_count"] == 0


def test_scheduler_respects_paused_interval_and_distributed_source_lock(
    db_session: Session,
) -> None:
    reset_memory_locks()
    now = datetime.now(timezone.utc)

    due = SourceRegistry(
        source_name="Due Source",
        source_url="https://official.example.gov.in/due",
        is_active=True,
        monitoring_frequency_minutes=720,
        last_checked_at=now - timedelta(hours=14),
    )
    paused = SourceRegistry(
        source_name="Paused Source",
        source_url="https://official.example.gov.in/paused",
        is_active=False,
        monitoring_frequency_minutes=60,
        last_checked_at=None,
    )
    not_due = SourceRegistry(
        source_name="Recent Source",
        source_url="https://official.example.gov.in/recent",
        is_active=True,
        monitoring_frequency_minutes=720,
        last_checked_at=now - timedelta(minutes=30),
    )
    locked = SourceRegistry(
        source_name="Locked Source",
        source_url="https://official.example.gov.in/locked",
        is_active=True,
        monitoring_frequency_minutes=720,
        last_checked_at=None,
    )
    db_session.add_all([due, paused, not_due, locked])
    db_session.commit()

    # Pre-acquire lock for `locked` to simulate another backend instance working on it.
    held = acquire_distributed_lock(f"source:{locked.id}", ttl_seconds=300)
    assert held is not None

    try:
        with patch("app.automation.scheduler.run_source_check") as mock_run:
            summary = run_due_sources_once(db_session, now=now)
            assert summary["checked_count"] == 1
            assert summary["checked_source_ids"] == [str(due.id)]
            assert summary["skipped_locked_count"] == 1
            assert summary["not_due_count"] == 1
            assert mock_run.call_count == 1
    finally:
        release_distributed_lock(held)


def test_run_scheduler_cycle_cli_executes_once_and_exits_zero(
    monkeypatch, capsys
) -> None:
    import app.run_scheduler_cycle as cli
    from contextlib import nullcontext

    fake_summary = {
        "skipped_lock_busy": False,
        "checked_count": 0,
        "not_due_count": 13,
    }
    monkeypatch.setattr(cli, "SessionLocal", lambda: nullcontext(object()))
    monkeypatch.setattr(cli, "run_scheduler_cycle", lambda _db: fake_summary)

    exit_code = cli.main()
    captured = capsys.readouterr()
    assert exit_code == 0
    assert '"not_due_count": 13' in captured.out
