"""Comprehensive tests for the Admin Dashboard & Opportunity Review Workflow."""

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.automation.locks import acquire_distributed_lock, release_distributed_lock
from app.core.security import hash_password
from app.models.automation import AdminUser, AutomationLog
from app.models.enums import AdminApprovalStatus, AdminRole, OpportunityStatus
from app.models.opportunity import Opportunity
from app.models.source import SourceRegistry
from app.models.taxonomy import Category, Sector


def _create_admin(db: Session, email: str, password: str, role: str) -> AdminUser:
    admin = AdminUser(
        email=email,
        full_name=f"Test {role.title()}",
        hashed_password=hash_password(password),
        role=role,
        is_active=True,
    )
    db.add(admin)
    db.commit()
    db.refresh(admin)
    return admin


def _login(client: TestClient, email: str, password: str) -> None:
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert resp.status_code == 200, resp.text


def _seed_taxonomy_and_sources(db: Session):
    cat_edu = Category(name="Education", slug="education", display_order=1, is_active=True)
    cat_health = Category(name="Health", slug="health", display_order=2, is_active=True)
    sec_edu = Sector(name="Education Sector", slug="education-sector", is_active=True)
    sec_health = Sector(name="Health Sector", slug="health-sector", is_active=True)
    src_a = SourceRegistry(
        source_name="Source Alpha",
        source_url="https://alpha.example.gov.in/grants",
        source_type="government",
        monitoring_method="html",
        monitoring_frequency_minutes=720,
        is_active=True,
    )
    src_b = SourceRegistry(
        source_name="Source Beta",
        source_url="https://beta.example.org/fellowships",
        source_type="foundation",
        monitoring_method="html",
        monitoring_frequency_minutes=720,
        is_active=False,
    )
    db.add_all([cat_edu, cat_health, sec_edu, sec_health, src_a, src_b])
    db.commit()
    for obj in (cat_edu, cat_health, sec_edu, sec_health, src_a, src_b):
        db.refresh(obj)
    return cat_edu, cat_health, sec_edu, sec_health, src_a, src_b


def test_admin_opportunity_filters_and_edit_workflow(
    client: TestClient, db_session: Session
) -> None:
    _create_admin(db_session, "super@grantscope.org", "StrongPass!1234", AdminRole.SUPER_ADMIN.value)
    cat_edu, cat_health, sec_edu, sec_health, src_a, src_b = _seed_taxonomy_and_sources(db_session)

    opp1 = Opportunity(
        slug="alpha-fellowship",
        title="Alpha Education Fellowship 2027-28",
        opportunity_type="fellowship",
        category_id=cat_edu.id,
        sector_id=sec_edu.id,
        source_id=src_a.id,
        original_source_url="https://alpha.example.gov.in/fellowship",
        status=OpportunityStatus.NEEDS_VERIFICATION.value,
        admin_approval_status=AdminApprovalStatus.PENDING.value,
    )
    opp2 = Opportunity(
        slug="beta-health-grant",
        title="Beta Rural Health Grant",
        opportunity_type="foundation_grant",
        category_id=cat_health.id,
        sector_id=sec_health.id,
        source_id=src_b.id,
        original_source_url="https://beta.example.org/health-grant",
        status=OpportunityStatus.NEEDS_VERIFICATION.value,
        admin_approval_status=AdminApprovalStatus.PENDING.value,
    )
    db_session.add_all([opp1, opp2])
    db_session.commit()

    _login(client, "super@grantscope.org", "StrongPass!1234")

    # Filter by opportunity_type
    r_type = client.get("/api/v1/admin/opportunities", params={"opportunity_type": "fellowship"})
    assert r_type.status_code == 200
    assert r_type.json()["total"] == 1
    assert r_type.json()["items"][0]["slug"] == "alpha-fellowship"

    # Filter by source_id
    r_src = client.get("/api/v1/admin/opportunities", params={"source_id": str(src_b.id)})
    assert r_src.status_code == 200
    assert r_src.json()["total"] == 1
    assert r_src.json()["items"][0]["slug"] == "beta-health-grant"

    # Filter by category and sector slugs
    r_cat = client.get(
        "/api/v1/admin/opportunities",
        params={"category": "education", "sector": "education-sector"},
    )
    assert r_cat.status_code == 200
    assert r_cat.json()["total"] == 1
    assert r_cat.json()["items"][0]["slug"] == "alpha-fellowship"

    # Edit extracted details via PATCH
    r_edit = client.patch(
        f"/api/v1/admin/opportunities/{opp1.id}",
        json={
            "title": "Alpha Education Fellowship — Revised 2027-28",
            "funding_amount_text": "Rs. 10 lakh per year",
            "funding_amount_min": 1000000,
            "official_application_url": "https://alpha.example.gov.in/apply",
            "eligible_applicants": "Registered Indian NGOs with 12A.",
        },
    )
    assert r_edit.status_code == 200
    updated = r_edit.json()["opportunity"]
    assert updated["title"] == "Alpha Education Fellowship — Revised 2027-28"
    assert updated["official_application_url"] == "https://alpha.example.gov.in/apply"
    assert float(updated["funding_amount_min"]) == 1000000.0

    # Verify audit log recorded the edit
    edit_log = db_session.scalar(
        select(AutomationLog).where(
            AutomationLog.event_type == "opportunity_update",
            AutomationLog.opportunity_id == opp1.id,
        )
    )
    assert edit_log is not None


def test_approve_publish_unpublish_and_reject_separation(
    client: TestClient, db_session: Session
) -> None:
    _create_admin(db_session, "editor@grantscope.org", "StrongPass!1234", AdminRole.EDITOR.value)
    opp = Opportunity(
        slug="review-flow-grant",
        title="Review Flow Grant 2027",
        opportunity_type="government_grant",
        original_source_url="https://example.gov.in/review-flow",
        status=OpportunityStatus.NEEDS_VERIFICATION.value,
        admin_approval_status=AdminApprovalStatus.PENDING.value,
    )
    db_session.add(opp)
    db_session.commit()

    _login(client, "editor@grantscope.org", "StrongPass!1234")

    # Cannot publish before approval
    r_pub_early = client.post(f"/api/v1/admin/opportunities/{opp.id}/publish")
    assert r_pub_early.status_code == 400

    # Request corrections keeps it unapproved
    r_corr = client.post(
        f"/api/v1/admin/opportunities/{opp.id}/request-corrections",
        json={"notes": "Missing deadline verification from official PDF."},
    )
    assert r_corr.status_code == 200
    assert r_corr.json()["status"] == "changes_requested"

    # Still cannot publish
    assert client.post(f"/api/v1/admin/opportunities/{opp.id}/publish").status_code == 400

    # Approve (strictly separated from publish)
    r_app = client.post(
        f"/api/v1/admin/opportunities/{opp.id}/approve",
        json={"notes": "Verified against official notice.", "source_authentic": True},
    )
    assert r_app.status_code == 200
    assert r_app.json()["opportunity"]["status"] == "approved"
    assert r_app.json()["opportunity"]["admin_approval_status"] == "approved"

    # Now publish works
    r_pub = client.post(f"/api/v1/admin/opportunities/{opp.id}/publish")
    assert r_pub.status_code == 200
    assert r_pub.json()["opportunity"]["status"] == "published"

    # Unpublish returns to approved/non-published
    r_unpub = client.post(f"/api/v1/admin/opportunities/{opp.id}/unpublish")
    assert r_unpub.status_code == 200
    assert r_unpub.json()["opportunity"]["status"] != "published"

    # Reject with reason blocks subsequent publishing
    r_rej = client.post(
        f"/api/v1/admin/opportunities/{opp.id}/reject",
        json={"reason": "Historical notice superseded by 2027 circular."},
    )
    assert r_rej.status_code == 200
    assert r_rej.json()["opportunity"]["status"] == "rejected"
    assert r_rej.json()["opportunity"]["admin_approval_status"] == "rejected"
    assert client.post(f"/api/v1/admin/opportunities/{opp.id}/publish").status_code == 400


def test_source_pause_and_distributed_lock_on_manual_run(
    client: TestClient, db_session: Session
) -> None:
    _create_admin(db_session, "super@grantscope.org", "StrongPass!1234", AdminRole.SUPER_ADMIN.value)
    _cat_e, _cat_h, _sec_e, _sec_h, src_active, src_paused = _seed_taxonomy_and_sources(db_session)

    _login(client, "super@grantscope.org", "StrongPass!1234")

    # Paused source cannot be manually run
    r_paused = client.post(f"/api/v1/admin/sources/{src_paused.id}/run")
    assert r_paused.status_code == 400

    # When distributed lock is held, manual check returns 409 Conflict
    handle = acquire_distributed_lock(f"source:{src_active.id}", ttl_seconds=60)
    assert handle is not None
    try:
        r_locked = client.post(f"/api/v1/admin/sources/{src_active.id}/run")
        assert r_locked.status_code == 409
    finally:
        release_distributed_lock(handle)


def test_admin_rbac_enforcement(client: TestClient, db_session: Session) -> None:
    _create_admin(db_session, "viewer@grantscope.org", "StrongPass!1234", AdminRole.VIEWER.value)
    _create_admin(db_session, "reviewer@grantscope.org", "StrongPass!1234", AdminRole.REVIEWER.value)
    _create_admin(db_session, "editor@grantscope.org", "StrongPass!1234", AdminRole.EDITOR.value)
    _cat_e, _cat_h, _sec_e, _sec_h, src_active, _src_b = _seed_taxonomy_and_sources(db_session)

    opp = Opportunity(
        slug="rbac-check-opp",
        title="RBAC Check Grant",
        opportunity_type="csr_funding",
        original_source_url="https://example.org/rbac",
        status=OpportunityStatus.NEEDS_VERIFICATION.value,
        admin_approval_status=AdminApprovalStatus.PENDING.value,
    )
    db_session.add(opp)
    db_session.commit()

    # Unauthenticated blocked
    assert client.get("/api/v1/admin/opportunities").status_code == 401

    # Viewer can read, cannot edit/approve/run source
    _login(client, "viewer@grantscope.org", "StrongPass!1234")
    assert client.get("/api/v1/admin/opportunities").status_code == 200
    assert client.patch(f"/api/v1/admin/opportunities/{opp.id}", json={"title": "Nope"}).status_code == 403
    assert client.post(f"/api/v1/admin/opportunities/{opp.id}/approve", json={}).status_code == 403
    assert client.post(f"/api/v1/admin/sources/{src_active.id}/run").status_code == 403

    # Reviewer can read and approve, cannot edit/publish/run source
    _login(client, "reviewer@grantscope.org", "StrongPass!1234")
    assert client.post(f"/api/v1/admin/opportunities/{opp.id}/approve", json={}).status_code == 200
    assert client.patch(f"/api/v1/admin/opportunities/{opp.id}", json={"title": "Nope"}).status_code == 403
    assert client.post(f"/api/v1/admin/opportunities/{opp.id}/publish").status_code == 403
    assert client.post(f"/api/v1/admin/sources/{src_active.id}/run").status_code == 403

    # Editor cannot manage admin users (super_admin only)
    _login(client, "editor@grantscope.org", "StrongPass!1234")
    assert client.get("/api/v1/admin/users").status_code == 403
