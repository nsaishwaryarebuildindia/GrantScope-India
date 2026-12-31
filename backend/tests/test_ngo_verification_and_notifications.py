"""Tests for NGO email verification, notification preferences, and safe funding alerts."""

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import jwt
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.ngo import _create_email_verification_token
from app.core.config import get_settings
from app.core.security import hash_password, require_secret_key
from app.models.enums import AdminApprovalStatus, OpportunityStatus
from app.models.ngo import NGOProfile, NGOUser, Notification
from app.models.opportunity import Opportunity
from app.models.taxonomy import Sector
from app.services.email_service import EmailSendResult
from app.services.notification_service import notify_eligible_ngos_for_opportunity


def _register(client: TestClient, email: str, org_name: str):
    res = client.post(
        "/api/v1/ngo/register",
        json={
            "email": email,
            "full_name": f"Lead {org_name}",
            "organisation_name": org_name,
            "password": "StrongVerify!1234",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_email_verification_success_expired_reuse_and_resend_rate_limit(
    client: TestClient, db_session: Session
) -> None:
    with (
        patch.object(get_settings(), "resend_api_key", "re_test_key"),
        patch("app.api.v1.ngo.send_email_verification_email") as mock_verify_email,
        patch("app.api.v1.ngo.send_ngo_welcome_email"),
    ):
        reg = _register(client, "verifyme@ngo.org", "Verify Trust")
        assert reg["is_email_verified"] is False
        assert reg["email_verified_at"] is None
        mock_verify_email.assert_called_once()

    user = db_session.scalar(select(NGOUser).where(NGOUser.email == "verifyme@ngo.org"))
    assert user is not None

    # Expired token rejected
    settings = get_settings()
    expired_token = jwt.encode(
        {
            "sub": str(user.id),
            "email": user.email,
            "scope": "ngo_email_verify",
            "exp": int((datetime.now(timezone.utc) - timedelta(hours=1)).timestamp()),
        },
        require_secret_key(),
        algorithm=settings.jwt_algorithm,
    )
    assert client.post("/api/v1/ngo/verify-email", json={"token": expired_token}).status_code == 400
    assert client.post("/api/v1/ngo/verify-email", json={"token": "not-a-valid-token"}).status_code == 400

    # Valid token verifies email once
    token = _create_email_verification_token(user)
    r_ok = client.post("/api/v1/ngo/verify-email", json={"token": token})
    assert r_ok.status_code == 200
    db_session.refresh(user)
    assert user.is_email_verified is True
    assert user.email_verified_at is not None

    # Reuse rejected
    r_reuse = client.post("/api/v1/ngo/verify-email", json={"token": token})
    assert r_reuse.status_code == 400

    # Resend returns generic 200 (no enumeration) and rate-limits after 3 calls/min
    assert client.post("/api/v1/ngo/resend-verification", json={"email": "unknown@ngo.org"}).status_code == 200
    assert client.post("/api/v1/ngo/resend-verification", json={"email": "verifyme@ngo.org"}).status_code == 200
    assert client.post("/api/v1/ngo/resend-verification", json={"email": "another@ngo.org"}).status_code == 200
    assert client.post("/api/v1/ngo/resend-verification", json={"email": "fourth@ngo.org"}).status_code == 429


def test_existing_account_compatibility_and_preferences_update(
    client: TestClient, db_session: Session
) -> None:
    # Simulate an existing NGO account created before verification rollout
    existing = NGOUser(
        email="legacy@ngo.org",
        full_name="Legacy Lead",
        hashed_password=hash_password("LegacyPass!1234"),
        is_active=True,
    )
    db_session.add(existing)
    db_session.commit()
    assert existing.is_email_verified is True
    assert existing.notify_funding_alerts is True
    assert existing.notify_application_updates is True

    r_login = client.post(
        "/api/v1/ngo/login",
        json={"email": "legacy@ngo.org", "password": "LegacyPass!1234"},
    )
    assert r_login.status_code == 200

    r_pref = client.put(
        "/api/v1/ngo/preferences",
        json={"notify_funding_alerts": False, "notify_application_updates": False},
    )
    assert r_pref.status_code == 200
    assert r_pref.json()["notify_funding_alerts"] is False
    assert r_pref.json()["notify_application_updates"] is False


def test_funding_alert_workflow_guards_duplicates_and_resend_failure(
    db_session: Session,
) -> None:
    sec = Sector(name="Education", slug="education", is_active=True)
    db_session.add(sec)
    db_session.flush()

    def _make_ngo(email: str, *, verified: bool, opt_in: bool) -> NGOUser:
        u = NGOUser(
            email=email,
            full_name=email,
            hashed_password=hash_password("SafePass!1234"),
            is_active=True,
            is_email_verified=verified,
            notify_funding_alerts=opt_in,
        )
        db_session.add(u)
        db_session.flush()
        db_session.add(
            NGOProfile(
                ngo_user_id=u.id,
                organisation_name=email,
                state="Karnataka",
                focus_sectors=["education"],
                has_12a=True,
                has_csr1=True,
            )
        )
        db_session.flush()
        return u

    verified_opt_in = _make_ngo("eligible@ngo.org", verified=True, opt_in=True)
    _make_ngo("unverified@ngo.org", verified=False, opt_in=True)
    _make_ngo("optedout@ngo.org", verified=True, opt_in=False)

    pending_opp = Opportunity(
        slug="pending-alert-opp",
        title="Pending Grant",
        opportunity_type="csr_funding",
        sector=sec,
        geographic_eligibility="Pan-India",
        registration_requirements="12A and CSR-1",
        eligible_applicants="Registered NGOs",
        original_source_url="https://example.org/pending",
        status=OpportunityStatus.NEEDS_VERIFICATION.value,
        admin_approval_status=AdminApprovalStatus.PENDING.value,
    )
    pub_opp = Opportunity(
        slug="pub-alert-opp",
        title="Published Education Grant",
        opportunity_type="csr_funding",
        sector=sec,
        geographic_eligibility="Pan-India",
        registration_requirements="12A and CSR-1",
        eligible_applicants="Registered NGOs",
        original_source_url="https://example.org/pub",
        status=OpportunityStatus.PUBLISHED.value,
        admin_approval_status=AdminApprovalStatus.APPROVED.value,
    )
    db_session.add_all([pending_opp, pub_opp])
    db_session.commit()

    # Pending opportunity is strictly blocked
    res_pending = notify_eligible_ngos_for_opportunity(db_session, pending_opp, send_emails=True)
    assert res_pending["blocked_unpublished"] == 1
    assert res_pending["notified"] == 0

    # Published opportunity with Resend failure is contained without crashing
    with (
        patch.object(get_settings(), "resend_api_key", "re_test_key"),
        patch(
            "app.services.notification_service.send_opportunity_notification_email",
            return_value=EmailSendResult(accepted=False, error="Simulated Resend outage"),
        ),
    ):
        res_pub = notify_eligible_ngos_for_opportunity(db_session, pub_opp, send_emails=True)

    assert res_pub["notified"] == 1
    assert res_pub["emails_failed"] == 1
    notifs = db_session.scalars(select(Notification)).all()
    assert len(notifs) == 1
    assert notifs[0].recipient_id == verified_opt_in.id
    assert notifs[0].delivery_status == "failed"

    # Second run prevents duplicate notifications
    res_dup = notify_eligible_ngos_for_opportunity(db_session, pub_opp, send_emails=False)
    assert res_dup["notified"] == 0
    assert res_dup["skipped_duplicate"] == 1


def test_email_mismatch_wrong_scope_persistence_and_security_email_not_suppressed(
    client: TestClient, db_session: Session
) -> None:
    from app.api.v1.ngo import _create_password_reset_token

    _register(client, "audit@ngo.org", "Audit Trust")
    user = db_session.scalar(select(NGOUser).where(NGOUser.email == "audit@ngo.org"))
    assert user is not None

    settings = get_settings()

    # Email-mismatched verification token rejected
    mismatched_token = jwt.encode(
        {
            "sub": str(user.id),
            "email": "someone-else@ngo.org",
            "scope": "ngo_email_verify",
            "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
        },
        require_secret_key(),
        algorithm=settings.jwt_algorithm,
    )
    assert client.post("/api/v1/ngo/verify-email", json={"token": mismatched_token}).status_code == 400

    # Wrong-scope token (password reset token) rejected by verify-email
    reset_tok = _create_password_reset_token(user)
    assert client.post("/api/v1/ngo/verify-email", json={"token": reset_tok}).status_code == 400

    # Preferences persist across logout and login
    assert (
        client.put(
            "/api/v1/ngo/preferences",
            json={"notify_funding_alerts": False, "notify_application_updates": False},
        ).status_code
        == 200
    )
    assert client.post("/api/v1/ngo/logout").status_code == 200
    assert client.get("/api/v1/ngo/me").status_code == 401
    r_login = client.post(
        "/api/v1/ngo/login",
        json={"email": "audit@ngo.org", "password": "StrongVerify!1234"},
    )
    assert r_login.status_code == 200
    me = client.get("/api/v1/ngo/me").json()
    assert me["notify_funding_alerts"] is False
    assert me["notify_application_updates"] is False

    # Essential security email (password reset) is NOT suppressed by optional preferences
    with (
        patch.object(get_settings(), "resend_api_key", "re_test_key"),
        patch("app.api.v1.ngo.send_password_reset_email") as mock_reset,
    ):
        assert client.post("/api/v1/ngo/forgot-password", json={"email": "audit@ngo.org"}).status_code == 200
        mock_reset.assert_called_once()


def test_default_funding_alert_never_sends_real_emails(db_session: Session) -> None:
    sec = Sector(name="Health", slug="health", is_active=True)
    db_session.add(sec)
    db_session.flush()
    u = NGOUser(
        email="inapp@ngo.org",
        full_name="InApp Only",
        hashed_password=hash_password("SafePass!1234"),
        is_active=True,
        is_email_verified=True,
        notify_funding_alerts=True,
    )
    db_session.add(u)
    db_session.flush()
    db_session.add(
        NGOProfile(
            ngo_user_id=u.id,
            organisation_name="InApp NGO",
            state="Maharashtra",
            focus_sectors=["health"],
            has_12a=True,
        )
    )
    opp = Opportunity(
        slug="inapp-grant",
        title="InApp Health Grant",
        opportunity_type="csr_funding",
        sector=sec,
        geographic_eligibility="Pan-India",
        registration_requirements="12A required",
        eligible_applicants="Registered NGOs",
        original_source_url="https://example.org/inapp",
        status=OpportunityStatus.PUBLISHED.value,
        admin_approval_status=AdminApprovalStatus.APPROVED.value,
    )
    db_session.add(opp)
    db_session.commit()

    with (
        patch.object(get_settings(), "resend_api_key", "re_test_key"),
        patch("app.services.notification_service.send_opportunity_notification_email") as mock_email,
    ):
        # Default send_emails=False never calls Resend
        result = notify_eligible_ngos_for_opportunity(db_session, opp)
        assert result["notified"] == 1
        assert result["emails_sent"] == 0
        mock_email.assert_not_called()


def test_unverified_ngo_strict_403_access_control(
    client: TestClient, db_session: Session
) -> None:
    pub_opp = Opportunity(
        slug="strict-gate-grant",
        title="Strict Gate Grant",
        opportunity_type="csr_funding",
        original_source_url="https://example.org/strict",
        status=OpportunityStatus.PUBLISHED.value,
        admin_approval_status=AdminApprovalStatus.APPROVED.value,
    )
    db_session.add(pub_opp)
    db_session.commit()

    # Register an unverified NGO
    reg = _register(client, "unverified-gate@ngo.org", "Unverified Gate Trust")
    assert reg["is_email_verified"] is False

    # Permitted routes for unverified NGOs
    assert client.get("/api/v1/ngo/me").status_code == 200
    assert client.put("/api/v1/ngo/profile", json={"state": "Karnataka"}).status_code == 200
    assert client.post("/api/v1/ngo/resend-verification", json={"email": "unverified-gate@ngo.org"}).status_code == 200
    assert client.post("/api/v1/ngo/forgot-password", json={"email": "unverified-gate@ngo.org"}).status_code == 200

    # Restricted funding workspace routes must return 403
    assert client.get("/api/v1/ngo/recommendations").status_code == 403
    assert client.get("/api/v1/ngo/saved").status_code == 403
    assert client.post("/api/v1/ngo/saved", json={"opportunity_id": str(pub_opp.id)}).status_code == 403
    assert client.delete(f"/api/v1/ngo/saved/{pub_opp.id}").status_code == 403
    assert client.get("/api/v1/ngo/applications").status_code == 403
    assert (
        client.post(
            "/api/v1/ngo/applications",
            json={"opportunity_id": str(pub_opp.id), "status": "interested"},
        ).status_code
        == 403
    )
    assert client.delete(f"/api/v1/ngo/applications/{pub_opp.id}").status_code == 403

    # Verify email unlocks all workspace endpoints
    user = db_session.scalar(select(NGOUser).where(NGOUser.email == "unverified-gate@ngo.org"))
    assert user is not None
    assert (
        client.post(
            "/api/v1/ngo/verify-email",
            json={"token": _create_email_verification_token(user)},
        ).status_code
        == 200
    )

    assert client.get("/api/v1/ngo/recommendations").status_code == 200
    assert client.get("/api/v1/ngo/saved").status_code == 200
    assert client.post("/api/v1/ngo/saved", json={"opportunity_id": str(pub_opp.id)}).status_code == 201
    assert client.delete(f"/api/v1/ngo/saved/{pub_opp.id}").status_code == 200
    assert client.get("/api/v1/ngo/applications").status_code == 200
    assert (
        client.post(
            "/api/v1/ngo/applications",
            json={"opportunity_id": str(pub_opp.id), "status": "interested"},
        ).status_code
        == 200
    )
    assert client.delete(f"/api/v1/ngo/applications/{pub_opp.id}").status_code == 200
    assert client.post("/api/v1/ngo/logout").status_code == 200


