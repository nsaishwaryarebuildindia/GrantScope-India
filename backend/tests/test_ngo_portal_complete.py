"""Comprehensive tests for the NGO Portal auth, reset flow, isolation, matching, and tracking."""

from datetime import date, timedelta
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.ngo import _create_password_reset_token
from app.core.config import get_settings
from app.models.enums import AdminApprovalStatus, OpportunityStatus
from app.models.ngo import NGOUser
from app.models.opportunity import Opportunity
from app.models.taxonomy import Sector
from app.services.matching_service import evaluate_match


def _register_ngo(
    client: TestClient,
    email: str,
    org_name: str,
    password: str = "StrongNgo!1234",
    *,
    db_session: Session | None = None,
):
    res = client.post(
        "/api/v1/ngo/register",
        json={
            "email": email,
            "full_name": f"Lead for {org_name}",
            "organisation_name": org_name,
            "password": password,
        },
    )
    assert res.status_code == 201, res.text
    if db_session is not None:
        from app.api.v1.ngo import _create_email_verification_token

        u = db_session.scalar(select(NGOUser).where(NGOUser.email == email.lower()))
        assert u is not None
        vr = client.post(
            "/api/v1/ngo/verify-email",
            json={"token": _create_email_verification_token(u)},
        )
        assert vr.status_code == 200, vr.text
    return res.json()


def test_ngo_forgot_and_reset_password_flow(
    client: TestClient, db_session: Session
) -> None:
    _register_ngo(client, "reset@ngo.org", "Reset Hope Trust", "OldPass!12345")

    # Unknown email returns generic 200 (no enumeration)
    r_unknown = client.post("/api/v1/ngo/forgot-password", json={"email": "missing@ngo.org"})
    assert r_unknown.status_code == 200
    assert "If an active account exists" in r_unknown.json()["message"]

    # Known email with mocked Resend sends reset email
    user = db_session.scalar(select(NGOUser).where(NGOUser.email == "reset@ngo.org"))
    assert user is not None
    with (
        patch.object(get_settings(), "resend_api_key", "re_test_key"),
        patch("app.api.v1.ngo.send_password_reset_email") as mock_send,
    ):
        r_forgot = client.post("/api/v1/ngo/forgot-password", json={"email": "reset@ngo.org"})
        assert r_forgot.status_code == 200
        mock_send.assert_called_once()
        sent_to, reset_url = mock_send.call_args.args
        assert sent_to == "reset@ngo.org"
        assert reset_url.startswith("http") and "/ngo/reset-password?token=" in reset_url

    token = _create_password_reset_token(user)

    # Invalid token rejected
    assert (
        client.post(
            "/api/v1/ngo/reset-password",
            json={"token": "bad.token.value", "new_password": "NewStrongPass!99"},
        ).status_code
        == 400
    )

    # Valid reset succeeds
    r_reset = client.post(
        "/api/v1/ngo/reset-password",
        json={"token": token, "new_password": "NewStrongPass!99"},
    )
    assert r_reset.status_code == 200

    # Reusing the same token fails (single-use bound to password hash)
    r_reuse = client.post(
        "/api/v1/ngo/reset-password",
        json={"token": token, "new_password": "AnotherPass!999"},
    )
    assert r_reuse.status_code == 400

    # Old password fails, new password succeeds
    assert client.post("/api/v1/ngo/login", json={"email": "reset@ngo.org", "password": "OldPass!12345"}).status_code == 401
    assert client.post("/api/v1/ngo/login", json={"email": "reset@ngo.org", "password": "NewStrongPass!99"}).status_code == 200


def test_ngo_profile_validation_and_published_only_guards(
    client: TestClient, db_session: Session
) -> None:
    _register_ngo(client, "guard@ngo.org", "Guard Foundation", db_session=db_session)

    # Reject javascript: website URL
    r_bad_url = client.put("/api/v1/ngo/profile", json={"website_url": "javascript:alert(1)"})
    assert r_bad_url.status_code == 422

    # Accept valid profile update
    r_ok = client.put(
        "/api/v1/ngo/profile",
        json={
            "website_url": "https://guard.org",
            "registration_type": "Society Registration Act",
            "year_established": 2018,
            "state": "Karnataka",
            "districts": ["Bengaluru"],
            "has_12a": True,
            "has_80g": True,
        },
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["website_url"] == "https://guard.org"

    # Create a pending (unapproved) and a published opportunity
    pending_opp = Opportunity(
        slug="pending-secret-grant",
        title="Pending Secret Grant",
        opportunity_type="government_grant",
        original_source_url="https://example.gov.in/pending",
        status=OpportunityStatus.NEEDS_VERIFICATION.value,
        admin_approval_status=AdminApprovalStatus.PENDING.value,
    )
    pub_opp = Opportunity(
        slug="public-open-grant",
        title="Public Open Grant",
        opportunity_type="csr_funding",
        original_source_url="https://example.org/public",
        status=OpportunityStatus.PUBLISHED.value,
        admin_approval_status=AdminApprovalStatus.APPROVED.value,
        application_deadline=date.today() + timedelta(days=30),
    )
    db_session.add_all([pending_opp, pub_opp])
    db_session.commit()

    # Cannot save or track pending opportunity
    assert client.post("/api/v1/ngo/saved", json={"opportunity_id": str(pending_opp.id)}).status_code == 404
    assert (
        client.post(
            "/api/v1/ngo/applications",
            json={"opportunity_id": str(pending_opp.id), "status": "interested"},
        ).status_code
        == 404
    )

    # Recommendations never expose pending opportunities
    recs = client.get("/api/v1/ngo/recommendations")
    assert recs.status_code == 200
    slugs = [r["opportunity"]["slug"] for r in recs.json()]
    assert "public-open-grant" in slugs
    assert "pending-secret-grant" not in slugs

    # Full application status flow on published opportunity
    for st in ("interested", "preparing", "applied", "under_review", "awarded", "rejected", "withdrawn"):
        r_app = client.post(
            "/api/v1/ngo/applications",
            json={"opportunity_id": str(pub_opp.id), "status": st, "notes": f"Stage {st}"},
        )
        assert r_app.status_code == 200, r_app.text
        assert r_app.json()["status"] == st
        if st == "applied":
            assert r_app.json()["submitted_at"] is not None

    # Delete tracked application
    assert client.delete(f"/api/v1/ngo/applications/{pub_opp.id}").status_code == 200
    assert client.get("/api/v1/ngo/applications").json() == []


def test_ngo_matching_experience_requirement(db_session: Session, client: TestClient) -> None:
    _register_ngo(client, "match@ngo.org", "Match Society")
    sec = Sector(name="Education", slug="education", is_active=True)
    db_session.add(sec)
    db_session.commit()
    user = db_session.scalar(select(NGOUser).where(NGOUser.email == "match@ngo.org"))
    assert user is not None and user.profile is not None
    profile = user.profile
    profile.focus_sectors = ["education"]
    profile.state = "Karnataka"
    profile.has_12a = True
    profile.has_csr1 = True
    profile.year_established = None

    opp = Opportunity(
        slug="exp-req-grant",
        title="Experience Required Grant",
        opportunity_type="csr_funding",
        sector=sec,
        geographic_eligibility="Pan-India",
        registration_requirements="12A and CSR-1 required",
        eligible_applicants="Registered NGOs with minimum 3 years of experience",
        original_source_url="https://example.org/exp",
        status=OpportunityStatus.PUBLISHED.value,
        admin_approval_status=AdminApprovalStatus.APPROVED.value,
    )

    res_missing = evaluate_match(profile, opp)
    assert any("year established" in m.lower() for m in res_missing["insufficient_info"])
    assert res_missing["eligibility_status"] != "strong_match"

    profile.year_established = 2015
    res_with_exp = evaluate_match(profile, opp)
    assert res_with_exp["match_score"] == 100
    assert res_with_exp["eligibility_status"] == "strong_match"
    assert any("3+ year experience" in r for r in res_with_exp["reasons"])


def test_ngo_cross_account_isolation_on_applications_and_saved(
    client: TestClient, db_session: Session
) -> None:
    pub_opp = Opportunity(
        slug="iso-grant",
        title="Isolation Test Grant",
        opportunity_type="foundation_grant",
        original_source_url="https://example.org/iso",
        status=OpportunityStatus.PUBLISHED.value,
        admin_approval_status=AdminApprovalStatus.APPROVED.value,
    )
    db_session.add(pub_opp)
    db_session.commit()

    # NGO A saves & tracks
    _register_ngo(client, "ngo-a@example.org", "NGO Alpha", db_session=db_session)
    assert client.post("/api/v1/ngo/saved", json={"opportunity_id": str(pub_opp.id)}).status_code == 201
    assert (
        client.post(
            "/api/v1/ngo/applications",
            json={"opportunity_id": str(pub_opp.id), "status": "applied", "notes": "Private A"},
        ).status_code
        == 200
    )

    # NGO B logs in and cannot see or delete NGO A's records
    _register_ngo(client, "ngo-b@example.org", "NGO Beta", db_session=db_session)
    assert client.get("/api/v1/ngo/saved").json() == []
    assert client.get("/api/v1/ngo/applications").json() == []
    assert client.delete(f"/api/v1/ngo/saved/{pub_opp.id}").status_code == 404
    assert client.delete(f"/api/v1/ngo/applications/{pub_opp.id}").status_code == 404
