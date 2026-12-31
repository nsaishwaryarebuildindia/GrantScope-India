"""Unit tests for Redis-backed rate limiting (no live Redis connection)."""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
import redis
from fastapi import HTTPException

from app.core.config import get_settings
from app.core.rate_limit import (
    check_rate_limit,
    reset_rate_limits,
    reset_redis_client,
)


def _fake_request(ip: str = "203.0.113.10"):
    return SimpleNamespace(client=SimpleNamespace(host=ip), headers={})


def test_redis_mode_missing_url_fails_loudly_without_memory_fallback(monkeypatch) -> None:
    monkeypatch.setenv("RATE_LIMIT_BACKEND", "redis")
    monkeypatch.setenv("REDIS_URL", "")
    get_settings.cache_clear()
    reset_redis_client()
    try:
        with pytest.raises(HTTPException) as exc:
            check_rate_limit(_fake_request(), scope="login", max_requests=5, window_seconds=60)
        assert exc.value.status_code == 503
        assert "REDIS_URL" in str(exc.value.detail)
    finally:
        get_settings.cache_clear()
        reset_redis_client()


def test_redis_mode_enforces_429_and_never_falls_back_on_error(monkeypatch) -> None:
    monkeypatch.setenv("RATE_LIMIT_BACKEND", "redis")
    monkeypatch.setenv("REDIS_URL", "rediss://default:placeholder@redis.example.com:6379")
    get_settings.cache_clear()
    reset_redis_client()

    mock_pipe = MagicMock()
    mock_pipe.execute.return_value = [0, 5, 1, True]  # current_count == max_requests
    mock_client = MagicMock()
    mock_client.pipeline.return_value = mock_pipe

    try:
        with patch("app.core.rate_limit.get_redis_client", return_value=mock_client):
            with pytest.raises(HTTPException) as exc:
                check_rate_limit(_fake_request(), scope="contact", max_requests=5, window_seconds=60)
            assert exc.value.status_code == 429

        mock_pipe.execute.side_effect = redis.ConnectionError("connection dropped")
        with patch("app.core.rate_limit.get_redis_client", return_value=mock_client):
            with pytest.raises(HTTPException) as exc:
                check_rate_limit(_fake_request(), scope="contact", max_requests=5, window_seconds=60)
            assert exc.value.status_code == 503
            assert "placeholder" not in str(exc.value.detail)
    finally:
        get_settings.cache_clear()
        reset_redis_client()


def test_memory_mode_preserved(monkeypatch) -> None:
    monkeypatch.setenv("RATE_LIMIT_BACKEND", "memory")
    get_settings.cache_clear()
    reset_rate_limits()
    try:
        req = _fake_request("203.0.113.20")
        check_rate_limit(req, scope="mem_test", max_requests=2, window_seconds=60)
        check_rate_limit(req, scope="mem_test", max_requests=2, window_seconds=60)
        with pytest.raises(HTTPException) as exc:
            check_rate_limit(req, scope="mem_test", max_requests=2, window_seconds=60)
        assert exc.value.status_code == 429
    finally:
        get_settings.cache_clear()
        reset_rate_limits()
