"""Phase 2C mocked tests for LinkedIn backend API routes (zero live LinkedIn calls)."""

from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.automation.linkedin_client import LinkedInAPIError, LinkedInPost
from app.core.security import hash_password
from app.models.automation import AdminUser, AutomationLog
from app.models.enums import AdminApprovalStatus, AdminRole, OpportunityStatus
from app.models.linkedin import LinkedInConnection
from app.models.opportunity import Opportunity
from app.services.oauth_state import reset_memory_oauth_states
from app.services.token_encryption import encrypt_token


def _make_admin(db: Session, email: str, role: str, password: str = "StrongLiPass!123") -> AdminUser:
    admin = AdminUser(
        email=email,
        full_name=f"Test {role}",
        hashed_password=hash_password(password),
        role=role,
        is_active=True,
    )
    db.add(admin)
    db.commit()
    db.refresh(admin)
    return admin


def _login(client: TestClient, email: str, password: str = "StrongLiPass!123") -> None:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200


def _fake_settings(fernet_key: str):
    s = MagicMock()
    s.linkedin_client_id = "test_client_id"
    s.linkedin_client_secret = "test_client_secret_never_leak"
    s.linkedin_redirect_uri = "http://localhost:3000/admin/linkedin/callback"
    s.linkedin_organization_id = "12345678"
    s.linkedin_api_version = "202501"
    s.linkedin_token_encryption_key = fernet_key
    s.rate_limit_backend = "memory"
    s.environment = "development"
    return s


def test_linkedin_routes_require_auth_and_enforce_rbac(client: TestClient, db_session: Session) -> None:
    # Unauthenticated requests rejected.
    assert client.get("/api/v1/admin/linkedin/status").status_code == 401
    assert client.get("/api/v1/admin/linkedin/oauth/start").status_code == 401
    assert client.post("/api/v1/admin/linkedin/oauth/callback", json={"code": "abcd", "state": "x" * 20}).status_code == 401
    assert client.post("/api/v1/admin/linkedin/disconnect").status_code == 401
    assert client.post("/api/v1/admin/linkedin/sync").status_code == 401
    assert client.get("/api/v1/admin/linkedin/posts").status_code == 401

    # Viewer can read status & posts, but cannot start OAuth, callback, disconnect, or sync.
    viewer = _make_admin(db_session, "viewer-li@example.org", AdminRole.VIEWER.value)
    _login(client, viewer.email)
    assert client.get("/api/v1/admin/linkedin/status").status_code == 200
    assert client.get("/api/v1/admin/linkedin/posts").status_code == 200
    assert client.get("/api/v1/admin/linkedin/oauth/start").status_code == 403
    assert client.post("/api/v1/admin/linkedin/oauth/callback", json={"code": "abcd", "state": "x" * 20}).status_code == 403
    assert client.post("/api/v1/admin/linkedin/disconnect").status_code == 403
    assert client.post("/api/v1/admin/linkedin/sync").status_code == 403


def test_oauth_start_unconfigured_returns_503(client: TestClient, db_session: Session) -> None:
    sa = _make_admin(db_session, "sa-unconf@example.org", AdminRole.SUPER_ADMIN.value)
    _login(client, sa.email)

    empty = MagicMock()
    empty.linkedin_client_id = ""
    empty.linkedin_client_secret = ""
    empty.linkedin_redirect_uri = ""
    empty.linkedin_organization_id = ""
    empty.linkedin_token_encryption_key = ""
    with patch("app.api.v1.linkedin.get_settings", return_value=empty):
        resp = client.get("/api/v1/admin/linkedin/oauth/start")
        assert resp.status_code == 503


def test_oauth_full_flow_state_binding_encryption_and_disconnect(
    client: TestClient, db_session: Session
) -> None:
    reset_memory_oauth_states()
    fernet_key = Fernet.generate_key().decode("utf-8")
    fake_s = _fake_settings(fernet_key)
    sa1 = _make_admin(db_session, "sa1-li@example.org", AdminRole.SUPER_ADMIN.value)
    sa2 = _make_admin(db_session, "sa2-li@example.org", AdminRole.SUPER_ADMIN.value)
    secret_access_tok = "LI_FAKE_ACCESS_TOKEN_987654"
    secret_refresh_tok = "LI_FAKE_REFRESH_TOKEN_654321"

    with (
        patch("app.api.v1.linkedin.get_settings", return_value=fake_s),
        patch("app.services.oauth_state.get_settings", return_value=fake_s),
        patch("app.services.token_encryption.get_settings", return_value=fake_s),
        patch(
            "app.api.v1.linkedin.exchange_authorization_code",
            return_value={
                "access_token": secret_access_tok,
                "refresh_token": secret_refresh_tok,
                "expires_in": 3600,
                "scope": "r_organization_social r_organization_admin",
            },
        ),
    ):
        # Start OAuth as sa1
        _login(client, sa1.email)
        start = client.get("/api/v1/admin/linkedin/oauth/start")
        assert start.status_code == 200
        state = start.json()["state"]
        auth_url = start.json()["authorization_url"]
        assert "https://www.linkedin.com/oauth/v2/authorization?" in auth_url
        assert "test_client_secret_never_leak" not in auth_url

        # Cross-admin callback attempt with sa1's state MUST fail (400)
        _login(client, sa2.email)
        cross = client.post(
            "/api/v1/admin/linkedin/oauth/callback",
            json={"code": "fake_code_123", "state": state},
        )
        assert cross.status_code == 400

        # Fresh start & valid POST callback (compatible with localhost:3000 -> 127.0.0.1:8000)
        _login(client, sa1.email)
        start2 = client.get("/api/v1/admin/linkedin/oauth/start")
        state2 = start2.json()["state"]
        cb = client.post(
            "/api/v1/admin/linkedin/oauth/callback",
            json={"code": "fake_code_456", "state": state2},
        )
        assert cb.status_code == 200
        body_text = cb.text
        assert cb.json()["connected"] is True
        assert cb.json()["organization_urn"] == "urn:li:organization:12345678"
        # NEVER leak tokens, secrets, or keys in API responses!
        assert secret_access_tok not in body_text
        assert secret_refresh_tok not in body_text
        assert "test_client_secret_never_leak" not in body_text
        assert fernet_key not in body_text

        # Replaying same state fails (400).
        replay = client.post(
            "/api/v1/admin/linkedin/oauth/callback",
            json={"code": "fake_code_456", "state": state2},
        )
        assert replay.status_code == 400

        # DB stores ciphertext, never plaintext token.
        conn = db_session.scalar(select(LinkedInConnection))
        assert conn is not None
        assert conn.access_token_encrypted is not None
        assert secret_access_tok not in conn.access_token_encrypted
        assert secret_refresh_tok not in (conn.refresh_token_encrypted or "")

        # Disconnect clears encrypted tokens.
        disc = client.post("/api/v1/admin/linkedin/disconnect")
        assert disc.status_code == 200
        assert disc.json()["connected"] is False
        db_session.refresh(conn)
        assert conn.access_token_encrypted is None
        assert conn.refresh_token_encrypted is None

        # Verify no secrets in AutomationLog messages.
        for lg in db_session.scalars(select(AutomationLog)).all():
            assert secret_access_tok not in lg.message
            assert secret_refresh_tok not in lg.message
            assert "fake_code_456" not in lg.message


def test_manual_sync_stages_opportunities_and_handles_api_errors(
    client: TestClient, db_session: Session
) -> None:
    fernet_key = Fernet.generate_key().decode("utf-8")
    fake_s = _fake_settings(fernet_key)
    editor = _make_admin(db_session, "editor-li@example.org", AdminRole.EDITOR.value)
    _login(client, editor.email)

    # Disconnected sync returns 400.
    assert client.post("/api/v1/admin/linkedin/sync").status_code == 400

    conn = LinkedInConnection(
        organization_urn="urn:li:organization:12345678",
        organization_name="Rebuild India Foundation",
        access_token_encrypted=encrypt_token("valid_mock_token", key=fernet_key),
        token_expires_at=datetime.now(timezone.utc) + timedelta(hours=2),
        status="connected",
    )
    db_session.add(conn)
    db_session.commit()

    mock_posts_client = MagicMock()
    mock_posts_client.list_organization_posts.return_value = [
        LinkedInPost(
            post_urn="urn:li:share:5001",
            text="Call for Proposals 2027: CSR funding grant for NGOs with 12A and CSR-1. Funding up to Rs. 30 lakh. Deadline: 30 April 2027.",
            post_url="https://www.linkedin.com/feed/update/urn:li:share:5001",
            published_at=datetime.now(timezone.utc),
        ),
        LinkedInPost(
            post_urn="urn:li:share:5002",
            text="Happy to welcome our new program coordinator to the team!",
            post_url="https://www.linkedin.com/feed/update/urn:li:share:5002",
            published_at=datetime.now(timezone.utc),
        ),
    ]

    with (
        patch("app.api.v1.linkedin.get_settings", return_value=fake_s),
        patch("app.services.token_encryption.get_settings", return_value=fake_s),
        patch("app.api.v1.linkedin.LinkedInPostsClient", return_value=mock_posts_client),
    ):
        sync = client.post("/api/v1/admin/linkedin/sync")
        assert sync.status_code == 200
        assert sync.json()["staged"] == 1
        assert sync.json()["non_funding_skipped"] == 1

        opp = db_session.scalar(select(Opportunity))
        assert opp is not None
        assert opp.status == OpportunityStatus.NEEDS_VERIFICATION.value
        assert opp.admin_approval_status == AdminApprovalStatus.PENDING.value

        # Posts history endpoint returns both ingested records.
        posts_resp = client.get("/api/v1/admin/linkedin/posts")
        assert posts_resp.status_code == 200
        assert len(posts_resp.json()) == 2

        # Rate limit error (429) handled safely.
        mock_posts_client.list_organization_posts.side_effect = LinkedInAPIError(
            "LinkedIn API daily rate limit exceeded.",
            status_code=429,
            error_category="rate_limited",
        )
        r429 = client.post("/api/v1/admin/linkedin/sync")
        assert r429.status_code == 429

        # Revoked/expired token (401) marks connection token_expired.
        mock_posts_client.list_organization_posts.side_effect = LinkedInAPIError(
            "LinkedIn access token is invalid or expired.",
            status_code=401,
            error_category="unauthorized",
        )
        r401 = client.post("/api/v1/admin/linkedin/sync")
        assert r401.status_code == 401
        db_session.refresh(conn)
        assert conn.status == "token_expired"
