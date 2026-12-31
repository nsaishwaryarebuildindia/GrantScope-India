"""Phase 4, 5, and 8 tests: NGO portal auth, profile, matching engine, saved opps, applications, notifications."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.enums import AdminApprovalStatus, OpportunityStatus
from app.models.opportunity import Opportunity
from app.models.taxonomy import Sector
from app.seed import seed_taxonomy


def test_ngo_register_profile_matching_saved_applications_and_notifications(
    client: TestClient, db_session: Session
) -> None:
    seed_taxonomy(db_session)
    edu_sector = db_session.query(Sector).filter(Sector.slug == "education-literacy").first()
    assert edu_sector is not None

    # Create a published test fixture opportunity directly inside the isolated in-memory test DB.
    opp = Opportunity(
        slug="test-fixture-edu-grant",
        title="Test Fixture Education Grant",
        sector_id=edu_sector.id,
        opportunity_type="foundation_grant",
        geographic_eligibility="Pan-India",
        registration_requirements="12A, 80G, CSR-1 required",
        eligible_applicants="Registered NGOs, Societies, Trusts, Section 8 companies",
        original_source_url="https://example.org/test-fixture-edu",
        status=OpportunityStatus.PUBLISHED.value,
        admin_approval_status=AdminApprovalStatus.APPROVED.value,
    )
    db_session.add(opp)
    db_session.commit()
    db_session.refresh(opp)

    # Unauthenticated access must fail.
    assert client.get("/api/v1/ngo/me").status_code == 401
    assert client.get("/api/v1/ngo/recommendations").status_code == 401

    # Register NGO user.
    reg = client.post(
        "/api/v1/ngo/register",
        json={
            "email": "ngo@example.org",
            "full_name": "Test Coordinator",
            "organisation_name": "Test Education Trust",
            "password": "NGOStrongPassword!123",
        },
    )
    assert reg.status_code == 201

    # Welcome notification should exist via mock provider.
    notifs = client.get("/api/v1/ngo/notifications")
    assert notifs.status_code == 200
    assert len(notifs.json()) == 1
    nid = notifs.json()[0]["id"]
    assert client.post(f"/api/v1/ngo/notifications/{nid}/read").status_code == 200

    # Update profile for strong match.
    prof = client.put(
        "/api/v1/ngo/profile",
        json={
            "state": "Karnataka",
            "focus_sectors": ["education-literacy"],
            "has_12a": True,
            "has_80g": True,
            "has_csr1": True,
        },
    )
    assert prof.status_code == 200

    # Verify email before accessing funding workspace endpoints.
    from app.api.v1.ngo import _create_email_verification_token
    from app.models.ngo import NGOUser
    ngo_user = db_session.query(NGOUser).filter(NGOUser.email == "ngo@example.org").first()
    assert ngo_user is not None
    assert (
        client.post(
            "/api/v1/ngo/verify-email",
            json={"token": _create_email_verification_token(ngo_user)},
        ).status_code
        == 200
    )

    recs = client.get("/api/v1/ngo/recommendations")
    assert recs.status_code == 200
    assert len(recs.json()) == 1
    assert recs.json()[0]["match_score"] == 100
    assert recs.json()[0]["eligibility_status"] == "strong_match"

    # Save & track application.
    assert client.post("/api/v1/ngo/saved", json={"opportunity_id": str(opp.id)}).status_code == 201
    assert len(client.get("/api/v1/ngo/saved").json()) == 1
    assert client.delete(f"/api/v1/ngo/saved/{opp.id}").status_code == 200

    app_res = client.post(
        "/api/v1/ngo/applications",
        json={"opportunity_id": str(opp.id), "status": "preparing", "notes": "Drafting proposal."},
    )
    assert app_res.status_code == 200
    assert client.get("/api/v1/ngo/applications").json()[0]["status"] == "preparing"

    # Logout clears session.
    assert client.post("/api/v1/ngo/logout").status_code == 200
