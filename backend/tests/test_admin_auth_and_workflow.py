"""Comprehensive security, RBAC, audit logging, and workflow tests for Stage 3."""

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import ADMIN_COOKIE_NAME, hash_password
from app.models.automation import AdminUser, AutomationLog
from app.models.enums import AdminRole


def _make_admin(db: Session, email: str, password: str, role: str) -> AdminUser:
    user = AdminUser(
        email=email,
        full_name=f"Test {role}",
        hashed_password=hash_password(password),
        role=role,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _login(client: TestClient, email: str, password: str):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def test_all_admin_endpoints_reject_unauthenticated_requests(client: TestClient) -> None:
    protected_gets = [
        "/api/v1/auth/me",
        "/api/v1/admin/overview",
        "/api/v1/admin/opportunities",
        "/api/v1/admin/sources",
        "/api/v1/admin/automation/overview",
        "/api/v1/admin/automation/jobs",
        "/api/v1/admin/automation/logs",
        "/api/v1/admin/users",
        "/api/v1/admin/settings",
    ]
    for path in protected_gets:
        res = client.get(path)
        assert res.status_code == 401, f"Expected 401 for {path}, got {res.status_code}"

    assert client.post("/api/v1/admin/sources", json={}).status_code == 401
    assert client.post("/api/v1/admin/opportunities", json={}).status_code == 401


def test_login_logout_cookie_and_audit_log(client: TestClient, db_session: Session) -> None:
    _make_admin(db_session, "admin@test.org", "StrongTestPass!1234", AdminRole.SUPER_ADMIN.value)

    bad = _login(client, "admin@test.org", "WrongPassword")
    assert bad.status_code == 401

    ok = _login(client, "admin@test.org", "StrongTestPass!1234")
    assert ok.status_code == 200
    assert ok.json()["user"]["email"] == "admin@test.org"
    assert ADMIN_COOKIE_NAME in ok.cookies
    set_cookie = ok.headers.get("set-cookie", "").lower()
    assert "httponly" in set_cookie
    assert "samesite=lax" in set_cookie

    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["role"] == "super_admin"

    out = client.post("/api/v1/auth/logout")
    assert out.status_code == 200

    # Verify audit trail captured failed login, login, and logout.
    events = set(db_session.scalars(select(AutomationLog.event_type)).all())
    assert {"admin_login_failed", "admin_login", "admin_logout"}.issubset(events)


def test_opportunity_approval_and_publishing_workflow(
    client: TestClient, db_session: Session
) -> None:
    _make_admin(db_session, "editor@test.org", "EditorTestPass!1234", AdminRole.EDITOR.value)
    assert _login(client, "editor@test.org", "EditorTestPass!1234").status_code == 200

    created = client.post(
        "/api/v1/admin/opportunities",
        json={
            "title": "Workflow Test Grant",
            "original_source_url": "https://example.org/official-notice",
            "opportunity_type": "foundation_grant",
            "short_description": "Test record inside isolated in-memory SQLite DB.",
        },
    )
    assert created.status_code == 201
    opp = created.json()["opportunity"]
    opp_id = opp["id"]
    opp_slug = opp["slug"]
    assert opp["status"] == "needs_verification"
    assert opp["admin_approval_status"] == "pending"

    # Must NOT be visible on public site before approval & publish.
    assert client.get(f"/api/v1/opportunities/{opp_slug}").status_code == 404

    # Must NOT allow publishing prior to approval.
    premature = client.post(f"/api/v1/admin/opportunities/{opp_id}/publish")
    assert premature.status_code == 400

    # Approve, then publish.
    approved = client.post(
        f"/api/v1/admin/opportunities/{opp_id}/approve",
        json={"notes": "Verified against source.", "source_authentic": True},
    )
    assert approved.status_code == 200
    assert approved.json()["opportunity"]["admin_approval_status"] == "approved"
    assert len(approved.json()["verification_history"]) == 2

    published = client.post(f"/api/v1/admin/opportunities/{opp_id}/publish")
    assert published.status_code == 200
    assert published.json()["opportunity"]["status"] == "published"

    # Now visible publicly.
    public_res = client.get(f"/api/v1/opportunities/{opp_slug}")
    assert public_res.status_code == 200

    # Unpublish removes from public view.
    unpublished = client.post(f"/api/v1/admin/opportunities/{opp_id}/unpublish")
    assert unpublished.status_code == 200
    assert unpublished.json()["opportunity"]["status"] == "approved"
    assert client.get(f"/api/v1/opportunities/{opp_slug}").status_code == 404


def test_rbac_permissions_enforced(client: TestClient, db_session: Session) -> None:
    _make_admin(db_session, "viewer@test.org", "ViewerPass!123456", AdminRole.VIEWER.value)
    _make_admin(db_session, "reviewer@test.org", "ReviewerPass!1234", AdminRole.REVIEWER.value)
    _make_admin(db_session, "super@test.org", "SuperPass!1234567", AdminRole.SUPER_ADMIN.value)

    # Viewer: read-only
    assert _login(client, "viewer@test.org", "ViewerPass!123456").status_code == 200
    assert client.get("/api/v1/admin/overview").status_code == 200
    assert client.get("/api/v1/admin/users").status_code == 403
    assert (
        client.post(
            "/api/v1/admin/sources",
            json={"source_name": "X", "source_url": "https://example.org/x"},
        ).status_code
        == 403
    )

    # Reviewer: cannot manage users or create sources
    assert _login(client, "reviewer@test.org", "ReviewerPass!1234").status_code == 200
    assert client.get("/api/v1/admin/users").status_code == 403

    # Super admin: can manage users, cannot self-deactivate
    login_super = _login(client, "super@test.org", "SuperPass!1234567")
    assert login_super.status_code == 200
    super_id = login_super.json()["user"]["id"]
    assert client.get("/api/v1/admin/users").status_code == 200
    assert (
        client.patch(f"/api/v1/admin/users/{super_id}", json={"is_active": False}).status_code
        == 400
    )


def test_source_management_and_safe_settings(client: TestClient, db_session: Session) -> None:
    _make_admin(db_session, "editor2@test.org", "EditorPass!123456", AdminRole.EDITOR.value)
    assert _login(client, "editor2@test.org", "EditorPass!123456").status_code == 200

    created = client.post(
        "/api/v1/admin/sources",
        json={
            "source_name": "Example Official Portal",
            "source_url": "https://example.org/grants",
            "source_type": "govt_website",
            "monitoring_method": "http_html",
        },
    )
    assert created.status_code == 201
    source_id = created.json()["id"]

    dup = client.post(
        "/api/v1/admin/sources",
        json={
            "source_name": "Duplicate",
            "source_url": "https://example.org/grants",
        },
    )
    assert dup.status_code == 409

    toggled = client.patch(f"/api/v1/admin/sources/{source_id}", json={"is_active": False})
    assert toggled.status_code == 200
    assert toggled.json()["is_active"] is False

    settings = client.get("/api/v1/admin/settings")
    assert settings.status_code == 200
    body = settings.json()
    assert "secret_key" not in body
    assert "gemini_api_key" not in body
    assert "database_url" not in body
    assert body["auto_publish_trusted_sources"] is False
    assert body["secret_key_configured"] is True
