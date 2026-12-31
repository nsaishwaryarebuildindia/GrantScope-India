"""Unit tests for the Resend email service using mocked HTTP responses."""

from unittest.mock import MagicMock, patch

from app.core.config import get_settings
from app.services.email_service import (
    send_contact_acknowledgement_email,
    send_ngo_welcome_email,
    send_opportunity_notification_email,
    send_password_reset_email,
)


def _mock_client(status_code: int, json_body: dict):
    resp = MagicMock()
    resp.status_code = status_code
    resp.content = b"{}"
    resp.json.return_value = json_body
    client = MagicMock()
    client.__enter__.return_value = client
    client.post.return_value = resp
    return client


def test_unconfigured_resend_returns_honest_failure(monkeypatch) -> None:
    monkeypatch.setenv("RESEND_API_KEY", "")
    get_settings.cache_clear()
    try:
        res = send_ngo_welcome_email("ngo@example.org", "Test", "Example Trust")
        assert res.accepted is False
        assert res.error is not None
        assert "RESEND_API_KEY" in res.error
    finally:
        get_settings.cache_clear()


def test_all_email_helpers_send_expected_payload(monkeypatch) -> None:
    monkeypatch.setenv("RESEND_API_KEY", "re_ephemeral_test_key")
    monkeypatch.setenv("RESEND_FROM_EMAIL", "onboarding@resend.dev")
    get_settings.cache_clear()
    mock_cli = _mock_client(200, {"id": "email_test_123"})
    try:
        with patch("app.services.email_service.httpx.Client", return_value=mock_cli):
            r1 = send_ngo_welcome_email("ngo@example.org", "Asha", "Rural Trust")
            r2 = send_password_reset_email("ngo@example.org", "https://example.org/reset?t=1")
            r3 = send_opportunity_notification_email(
                "ngo@example.org",
                "Test Grant",
                "Summary text",
                "https://example.org/opportunities/test-grant",
            )
            r4 = send_contact_acknowledgement_email("user@example.org", "Ravi", "Source Tip")

        for r in (r1, r2, r3, r4):
            assert r.accepted is True
            assert r.email_id == "email_test_123"
            assert r.http_status == 200

        call = mock_cli.post.call_args
        assert call.args[0] == "https://api.resend.com/emails"
        assert call.kwargs["headers"]["Authorization"] == "Bearer re_ephemeral_test_key"
        assert call.kwargs["json"]["from"] == "onboarding@resend.dev"
    finally:
        get_settings.cache_clear()


def test_resend_rejection_handled_without_leaking_key(monkeypatch) -> None:
    monkeypatch.setenv("RESEND_API_KEY", "re_ephemeral_secret_never_leak")
    get_settings.cache_clear()
    mock_cli = _mock_client(403, {"message": "Sender domain not verified."})
    try:
        with patch("app.services.email_service.httpx.Client", return_value=mock_cli):
            res = send_contact_acknowledgement_email("a@example.org", "A", "Hello")
        assert res.accepted is False
        assert res.http_status == 403
        assert "re_ephemeral_secret_never_leak" not in (res.error or "")
    finally:
        get_settings.cache_clear()
