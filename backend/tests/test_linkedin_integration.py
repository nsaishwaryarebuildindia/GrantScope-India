"""Phase 2B mocked tests for LinkedIn backend foundation (zero live LinkedIn calls)."""

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch
from uuid import uuid4

import httpx
import pytest
import redis
from cryptography.fernet import Fernet
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.automation.linkedin_client import LinkedInAPIError, LinkedInPost, LinkedInPostsClient
from app.automation.linkedin_sync import ingest_linkedin_posts
from app.models.automation import AutomationLog
from app.models.enums import AdminApprovalStatus, OpportunityStatus
from app.models.linkedin import LinkedInConnection, LinkedInIngestedPost
from app.models.opportunity import Opportunity
from app.services.oauth_state import (
    OAuthStateError,
    consume_oauth_state,
    issue_oauth_state,
    reset_memory_oauth_states,
)
from app.services.token_encryption import (
    TokenEncryptionError,
    decrypt_token,
    encrypt_token,
)


def test_token_encryption_roundtrip_missing_key_and_wrong_key() -> None:
    key1 = Fernet.generate_key().decode("utf-8")
    key2 = Fernet.generate_key().decode("utf-8")
    secret_token = "li_test_secret_token_do_not_expose_12345"

    ct = encrypt_token(secret_token, key=key1)
    assert ct != secret_token
    assert secret_token not in ct
    assert decrypt_token(ct, key=key1) == secret_token

    # Wrong key fails safely without leaking secret.
    with pytest.raises(TokenEncryptionError) as exc_wrong:
        decrypt_token(ct, key=key2)
    assert secret_token not in str(exc_wrong.value)

    # Missing key fails safely.
    with patch("app.services.token_encryption.get_settings") as mock_settings:
        mock_settings.return_value.linkedin_token_encryption_key = ""
        with pytest.raises(TokenEncryptionError):
            encrypt_token(secret_token)


def test_oauth_state_memory_single_use_expiry_and_admin_binding() -> None:
    reset_memory_oauth_states()
    admin_a = uuid4()
    admin_b = uuid4()

    with patch("app.services.oauth_state.get_settings") as mock_settings:
        mock_settings.return_value.rate_limit_backend = "memory"

        state = issue_oauth_state(admin_a, ttl_seconds=60)
        assert len(state) >= 32

        # Wrong admin rejected.
        with pytest.raises(OAuthStateError):
            consume_oauth_state(state, admin_b)

        # After failed attempt state is already popped (single-use anti-replay).
        with pytest.raises(OAuthStateError):
            consume_oauth_state(state, admin_a)

        # Valid consumption succeeds once, replay fails.
        state2 = issue_oauth_state(admin_a, ttl_seconds=60)
        consume_oauth_state(state2, admin_a)
        with pytest.raises(OAuthStateError):
            consume_oauth_state(state2, admin_a)

        # Expired state rejected.
        expired = issue_oauth_state(admin_a, ttl_seconds=-1)
        with pytest.raises(OAuthStateError):
            consume_oauth_state(expired, admin_a)


def test_oauth_state_redis_uses_set_ex_and_atomic_getdel() -> None:
    admin_id = uuid4()
    fake_redis = MagicMock()
    fake_redis.getdel.return_value = str(admin_id)

    with (
        patch("app.services.oauth_state.get_settings") as mock_settings,
        patch("app.services.oauth_state.get_redis_client", return_value=fake_redis),
    ):
        mock_settings.return_value.rate_limit_backend = "redis"

        state = issue_oauth_state(admin_id, ttl_seconds=600)
        fake_redis.set.assert_called_once()
        _, kwargs = fake_redis.set.call_args
        assert kwargs.get("ex") == 600

        consume_oauth_state(state, admin_id)
        fake_redis.getdel.assert_called_once()

        # Redis outage fails closed.
        fake_redis.getdel.side_effect = redis.ConnectionError("down")
        with pytest.raises(OAuthStateError):
            consume_oauth_state(state, admin_id)


def test_linkedin_client_headers_and_error_handling() -> None:
    secret_tok = "FAKE_BEARER_TOKEN_NEVER_LEAK"
    captured_headers: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured_headers.update(dict(request.headers))
        return httpx.Response(
            200,
            json={
                "elements": [
                    {
                        "id": "urn:li:share:1234567890",
                        "commentary": "Grant call for proposals 2027!",
                        "createdAt": 1798502400000,
                    }
                ]
            },
        )

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as http_client:
        client = LinkedInPostsClient(api_version="202501", http_client=http_client)
        posts = client.list_organization_posts(
            organization_urn="urn:li:organization:999999",
            access_token=secret_tok,
        )

    assert len(posts) == 1
    assert posts[0].post_urn == "urn:li:share:1234567890"
    assert captured_headers.get("linkedin-version") == "202501"
    assert captured_headers.get("x-restli-protocol-version") == "2.0.0"
    assert captured_headers.get("authorization") == f"Bearer {secret_tok}"

    # Verify 401, 403, 429, and network errors never leak bearer token.
    for code, expected_cat in [(401, "unauthorized"), (403, "forbidden"), (429, "rate_limited")]:
        t = httpx.MockTransport(lambda _req, c=code: httpx.Response(c, json={"message": "err"}))
        with httpx.Client(transport=t) as hc:
            c_obj = LinkedInPostsClient(api_version="202501", http_client=hc)
            with pytest.raises(LinkedInAPIError) as exc:
                c_obj.list_organization_posts(
                    organization_urn="urn:li:organization:999999",
                    access_token=secret_tok,
                )
            assert exc.value.error_category == expected_cat
            assert secret_tok not in str(exc.value)

    def net_err(_req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom")

    with httpx.Client(transport=httpx.MockTransport(net_err)) as hc:
        c_obj = LinkedInPostsClient(api_version="202501", http_client=hc)
        with pytest.raises(LinkedInAPIError) as exc:
            c_obj.list_organization_posts(
                organization_urn="urn:li:organization:999999",
                access_token=secret_tok,
            )
        assert exc.value.error_category == "network_error"
        assert secret_tok not in str(exc.value)


def test_linkedin_sync_dedup_non_funding_staging_and_no_pdf_fetch(db_session: Session) -> None:
    conn = LinkedInConnection(
        organization_urn="urn:li:organization:111111",
        organization_name="Rebuild India Foundation",
        status="connected",
    )
    db_session.add(conn)
    db_session.commit()
    db_session.refresh(conn)

    funding_post = LinkedInPost(
        post_urn="urn:li:share:1001",
        text=(
            "Call for Proposals 2027: CSR funding grant for NGOs registered under 12A and CSR-1. "
            "Funding up to Rs. 25 lakh. Deadline: 31 March 2027. "
            "Guidelines: https://www.linkedin.com/fake-file.pdf <script>alert(1)</script>"
        ),
        post_url="https://www.linkedin.com/feed/update/urn:li:share:1001",
        published_at=datetime.now(timezone.utc),
    )
    non_funding_post = LinkedInPost(
        post_urn="urn:li:share:1002",
        text="Warm wishes to all our partners and team members on our annual foundation day!",
        post_url="https://www.linkedin.com/feed/update/urn:li:share:1002",
        published_at=datetime.now(timezone.utc),
    )

    with patch("app.automation.runner._fetch_linked_pdfs") as mock_pdf_fetch:
        summary = ingest_linkedin_posts(
            db_session,
            connection=conn,
            posts=[funding_post, non_funding_post],
        )
        # External PDF fetcher must NEVER be called for LinkedIn posts!
        mock_pdf_fetch.assert_not_called()

    assert summary["staged"] == 1
    assert summary["non_funding_skipped"] == 1

    opps = db_session.scalars(select(Opportunity)).all()
    assert len(opps) == 1
    opp = opps[0]
    # Safety: never auto-published!
    assert opp.status == OpportunityStatus.NEEDS_VERIFICATION.value
    assert opp.admin_approval_status == AdminApprovalStatus.PENDING.value
    # Confirm HTML wrapper escaped script tags so BeautifulSoup never parses executable markup.
    from app.automation.linkedin_sync import _wrap_post_as_safe_html
    wrapped = _wrap_post_as_safe_html(funding_post, conn.organization_name)
    assert "<script>" not in wrapped
    assert "&lt;script&gt;" in wrapped

    # Re-syncing identical posts detects duplicates without creating extra records.
    repeat = ingest_linkedin_posts(
        db_session,
        connection=conn,
        posts=[funding_post, non_funding_post],
    )
    assert repeat["duplicate"] == 2
    assert repeat["staged"] == 0
    assert len(db_session.scalars(select(Opportunity)).all()) == 1
    assert len(db_session.scalars(select(LinkedInIngestedPost)).all()) == 2

    # Ensure no sensitive token wording leaked in AutomationLog.
    logs = db_session.scalars(select(AutomationLog)).all()
    for lg in logs:
        assert "Bearer" not in lg.message
