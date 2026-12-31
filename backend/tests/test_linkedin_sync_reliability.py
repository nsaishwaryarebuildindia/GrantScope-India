"""Tests for LinkedIn API version 202611, distributed lock, sync history API, and one-shot CLI."""

from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.automation.linkedin_client import LinkedInPost
from app.automation.locks import acquire_distributed_lock, release_distributed_lock
from app.core.config import get_settings
from app.core.security import hash_password
from app.models.automation import AdminUser
from app.models.enums import AdminRole
from app.models.linkedin import LinkedInConnection
from app.run_linkedin_sync import run_linkedin_sync_once
from app.services.token_encryption import encrypt_token


def _create_admin(db: Session, email: str, role: str) -> AdminUser:
    admin = AdminUser(
        email=email,
        full_name=f"Test {role}",
        hashed_password=hash_password("StrongPass!1234"),
        role=role,
        is_active=True,
    )
    db.add(admin)
    db.commit()
    db.refresh(admin)
    return admin


def test_default_linkedin_api_version_is_202611() -> None:
    assert get_settings().linkedin_api_version == "202611"


def test_linkedin_sync_distributed_lock_and_history_endpoint(
    client: TestClient, db_session: Session
) -> None:
    fernet_key = Fernet.generate_key().decode("ascii")
    _create_admin(db_session, "super-li@grantscope.org", AdminRole.SUPER_ADMIN.value)
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "super-li@grantscope.org", "password": "StrongPass!1234"},
        ).status_code
        == 200
    )

    with patch.object(get_settings(), "linkedin_token_encryption_key", fernet_key):
        conn = LinkedInConnection(
            organization_urn="urn:li:organization:123456",
            organization_name="Rebuild India Foundation",
            access_token_encrypted=encrypt_token("fake-access-token"),
            token_expires_at=datetime.now(timezone.utc) + timedelta(days=30),
            status="connected",
        )
        db_session.add(conn)
        db_session.commit()
        db_session.refresh(conn)

        # When lock is held, manual sync returns 409 Conflict
        held = acquire_distributed_lock(f"linkedin:sync:{conn.id}", ttl_seconds=60)
        assert held is not None
        try:
            r_locked = client.post("/api/v1/admin/linkedin/sync")
            assert r_locked.status_code == 409
        finally:
            release_distributed_lock(held)

        # CLI skips cleanly when lock is held
        held2 = acquire_distributed_lock(f"linkedin:sync:{conn.id}", ttl_seconds=60)
        assert held2 is not None
        try:
            cli_locked = run_linkedin_sync_once(db_session)
            assert cli_locked == {"skipped": True, "reason": "lock_busy"}
        finally:
            release_distributed_lock(held2)

        # CLI runs cleanly when unlocked and writes sync history
        fake_client = MagicMock()
        fake_client.list_organization_posts.return_value = [
            LinkedInPost(
                post_urn="urn:li:share:999000111",
                text="General foundation update about our annual team meeting in Bengaluru.",
                published_at=datetime.now(timezone.utc),
            )
        ]
        cli_ok = run_linkedin_sync_once(db_session, posts_client=fake_client)
        assert cli_ok["skipped"] is False
        assert cli_ok["received"] == 1

    # History endpoint returns persisted sync entry
    r_hist = client.get("/api/v1/admin/linkedin/history")
    assert r_hist.status_code == 200
    assert len(r_hist.json()) >= 1
    assert r_hist.json()[0]["event_type"] == "linkedin_sync_completed"
