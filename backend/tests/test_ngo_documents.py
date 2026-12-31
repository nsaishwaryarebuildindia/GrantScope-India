"""Comprehensive tests for private NGO registration document uploads and admin review."""

import io
from unittest.mock import patch
from uuid import UUID

from fastapi.testclient import TestClient
from pypdf import PdfWriter
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.models.automation import AdminUser, AutomationLog
from app.models.enums import AdminRole
from app.models.ngo import NGODocument, NGOUser, Notification
from app.services.storage_service import (
    StorageNotConfiguredError,
    get_memory_storage_backend,
    get_storage_backend,
)


def _make_valid_pdf_bytes() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def _make_encrypted_pdf_bytes() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.encrypt("secret")
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def _make_valid_jpeg_bytes() -> bytes:
    return b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"


def _make_valid_png_bytes() -> bytes:
    return b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"


def _register_ngo(client: TestClient, email: str, org_name: str) -> dict:
    res = client.post(
        "/api/v1/ngo/register",
        json={
            "email": email,
            "full_name": f"Lead {org_name}",
            "organisation_name": org_name,
            "password": "StrongDocPass!1234",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def _login_admin(client: TestClient, db: Session, email: str, role: str) -> AdminUser:
    admin = AdminUser(
        email=email,
        full_name=f"Admin {role}",
        hashed_password=hash_password("StrongAdmin!1234"),
        role=role,
        is_active=True,
    )
    db.add(admin)
    db.commit()
    db.refresh(admin)
    r = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongAdmin!1234"},
    )
    assert r.status_code == 200, r.text
    return admin


def test_valid_pdf_jpeg_png_uploads_and_unverified_ngo_allowed(
    client: TestClient, db_session: Session
) -> None:
    storage = get_memory_storage_backend()
    storage.clear()

    reg = _register_ngo(client, "docs@ngo.org", "Docs Trust")
    assert reg["is_email_verified"] is False  # Unverified NGOs may upload onboarding docs

    r_pdf = client.post(
        "/api/v1/ngo/documents/12a",
        files={"file": ("../../evil path/cert_12a.pdf", _make_valid_pdf_bytes(), "application/pdf")},
    )
    assert r_pdf.status_code == 200, r_pdf.text
    body = r_pdf.json()
    assert body["document_type"] == "12a"
    assert body["original_filename"] == "cert_12a.pdf"
    assert body["content_type"] == "application/pdf"
    assert body["security_scan_status"] == "unscanned"
    assert body["verification_status"] == "pending"
    assert "object_key" not in body  # Never leak private object key

    r_jpg = client.post(
        "/api/v1/ngo/documents/80g",
        files={"file": ("cert_80g.jpg", _make_valid_jpeg_bytes(), "image/jpeg")},
    )
    assert r_jpg.status_code == 200, r_jpg.text
    assert r_jpg.json()["content_type"] == "image/jpeg"

    r_png = client.post(
        "/api/v1/ngo/documents/csr1",
        files={"file": ("cert_csr1.png", _make_valid_png_bytes(), "image/png")},
    )
    assert r_png.status_code == 200, r_png.text
    assert r_png.json()["content_type"] == "image/png"

    # Download URL returns private short-lived link
    r_dl = client.get("/api/v1/ngo/documents/12a/download-url")
    assert r_dl.status_code == 200
    assert r_dl.json()["expires_in_seconds"] <= 600

    # List returns all 3 documents without object keys
    listed = client.get("/api/v1/ngo/documents")
    assert listed.status_code == 200
    assert len(listed.json()) == 3
    assert all("object_key" not in d for d in listed.json())


def test_file_security_rejects_spoofed_malformed_encrypted_oversized_and_js_pdfs(
    client: TestClient,
) -> None:
    _register_ngo(client, "sec@ngo.org", "Security Trust")

    # Unsupported extension
    assert (
        client.post(
            "/api/v1/ngo/documents/12a",
            files={"file": ("script.exe", b"MZfake", "application/octet-stream")},
        ).status_code
        == 400
    )

    # Spoofed extension / fake PDF magic bytes
    assert (
        client.post(
            "/api/v1/ngo/documents/12a",
            files={"file": ("fake.pdf", b"not a real pdf", "application/pdf")},
        ).status_code
        == 400
    )

    # Mismatched MIME type
    assert (
        client.post(
            "/api/v1/ngo/documents/12a",
            files={"file": ("real.pdf", _make_valid_pdf_bytes(), "image/png")},
        ).status_code
        == 400
    )

    # Malformed PDF starting with %PDF-
    assert (
        client.post(
            "/api/v1/ngo/documents/12a",
            files={"file": ("broken.pdf", b"%PDF-1.4 garbage truncated", "application/pdf")},
        ).status_code
        == 400
    )

    # Encrypted PDF rejected
    assert (
        client.post(
            "/api/v1/ngo/documents/12a",
            files={"file": ("locked.pdf", _make_encrypted_pdf_bytes(), "application/pdf")},
        ).status_code
        == 400
    )

    # Reset rate limit bucket after the first 5 attempts in this single test
    from app.core.rate_limit import reset_rate_limits
    reset_rate_limits()

    # Suspicious PDF containing /JavaScript rejected
    js_pdf = _make_valid_pdf_bytes() + b"\n/JavaScript (app.alert(1))"
    assert (
        client.post(
            "/api/v1/ngo/documents/12a",
            files={"file": ("evil.pdf", js_pdf, "application/pdf")},
        ).status_code
        == 400
    )

    # Oversized file (> 5 MB) rejected
    oversized = b"%PDF-1.4" + b"0" * (5 * 1024 * 1024 + 10)
    assert (
        client.post(
            "/api/v1/ngo/documents/12a",
            files={"file": ("huge.pdf", oversized, "application/pdf")},
        ).status_code
        == 400
    )


def test_cross_ngo_isolation_rate_limit_and_delete(
    client: TestClient, db_session: Session
) -> None:
    storage = get_memory_storage_backend()
    storage.clear()

    _register_ngo(client, "owner@ngo.org", "Owner Trust")
    r_up = client.post(
        "/api/v1/ngo/documents/12a",
        files={"file": ("owner.pdf", _make_valid_pdf_bytes(), "application/pdf")},
    )
    assert r_up.status_code == 200
    doc_row = db_session.scalar(select(NGODocument))
    assert doc_row is not None
    stored_key = doc_row.object_key
    assert storage.has_object(stored_key)

    # Another NGO cannot list, download, or delete owner's document (404)
    _register_ngo(client, "other@ngo.org", "Other Trust")
    assert client.get("/api/v1/ngo/documents").json() == []
    assert client.get("/api/v1/ngo/documents/12a/download-url").status_code == 404
    assert client.delete("/api/v1/ngo/documents/12a").status_code == 404

    # Rate limit triggers after 5 uploads per minute for the same NGO
    for i in range(5):
        r = client.post(
            "/api/v1/ngo/documents/fcra",
            files={"file": (f"fcra_{i}.pdf", _make_valid_pdf_bytes(), "application/pdf")},
        )
        assert r.status_code == 200, r.text
    r_rl = client.post(
        "/api/v1/ngo/documents/fcra",
        files={"file": ("fcra_6.pdf", _make_valid_pdf_bytes(), "application/pdf")},
    )
    assert r_rl.status_code == 429

    # Owner deletes document -> removed from storage and DB
    client.post("/api/v1/ngo/login", json={"email": "owner@ngo.org", "password": "StrongDocPass!1234"})
    assert client.delete("/api/v1/ngo/documents/12a").status_code == 200
    assert not storage.has_object(stored_key)
    assert db_session.scalar(select(NGODocument).where(NGODocument.id == doc_row.id)) is None


def test_admin_review_rbac_audit_log_and_replace_resets_status(
    client: TestClient, db_session: Session
) -> None:
    storage = get_memory_storage_backend()
    storage.clear()

    reg = _register_ngo(client, "review@ngo.org", "Review Trust")
    ngo_id = reg["id"]
    r_up = client.post(
        "/api/v1/ngo/documents/12a",
        files={"file": ("v1.pdf", _make_valid_pdf_bytes(), "application/pdf")},
    )
    assert r_up.status_code == 200
    doc_id = r_up.json()["id"]
    old_key = db_session.scalar(select(NGODocument).where(NGODocument.id == UUID(doc_id))).object_key
    client.post("/api/v1/ngo/logout")

    # Viewer can list, cannot download or review
    _login_admin(client, db_session, "viewer-doc@grantscope.org", AdminRole.VIEWER.value)
    assert client.get(f"/api/v1/admin/ngos/{ngo_id}/documents").status_code == 200
    assert client.get(f"/api/v1/admin/ngos/documents/{doc_id}/download-url").status_code == 403
    assert (
        client.post(
            f"/api/v1/admin/ngos/documents/{doc_id}/review",
            json={"decision": "verified"},
        ).status_code
        == 403
    )

    # Reviewer can download, reject (with mandatory reason), and verify
    _login_admin(client, db_session, "reviewer-doc@grantscope.org", AdminRole.REVIEWER.value)
    assert client.get(f"/api/v1/admin/ngos/documents/{doc_id}/download-url").status_code == 200

    # Reject without reason fails (400)
    assert (
        client.post(
            f"/api/v1/admin/ngos/documents/{doc_id}/review",
            json={"decision": "rejected", "rejection_reason": ""},
        ).status_code
        == 400
    )

    # Reject with reason succeeds and creates in-app notification
    r_rej = client.post(
        f"/api/v1/admin/ngos/documents/{doc_id}/review",
        json={"decision": "rejected", "rejection_reason": "Certificate scan is illegible."},
    )
    assert r_rej.status_code == 200
    assert r_rej.json()["verification_status"] == "rejected"
    ngo_user = db_session.scalar(select(NGOUser).where(NGOUser.email == "review@ngo.org"))
    assert ngo_user is not None and ngo_user.profile is not None
    assert ngo_user.profile.has_12a is False
    assert (
        db_session.scalar(
            select(Notification).where(
                Notification.recipient_id == ngo_user.id,
                Notification.category == "document_review",
            )
        )
        is not None
    )

    # Verify succeeds, updates profile flag, and writes audit log
    r_ver = client.post(
        f"/api/v1/admin/ngos/documents/{doc_id}/review",
        json={"decision": "verified"},
    )
    assert r_ver.status_code == 200
    assert r_ver.json()["verification_status"] == "verified"
    db_session.refresh(ngo_user.profile)
    assert ngo_user.profile.has_12a is True
    assert (
        db_session.scalar(
            select(AutomationLog).where(AutomationLog.event_type == "ngo_document_verified")
        )
        is not None
    )

    # Replacing document resets status to pending and deletes old storage object
    client.post("/api/v1/ngo/login", json={"email": "review@ngo.org", "password": "StrongDocPass!1234"})
    r_rep = client.post(
        "/api/v1/ngo/documents/12a",
        files={"file": ("v2.pdf", _make_valid_pdf_bytes(), "application/pdf")},
    )
    assert r_rep.status_code == 200
    assert r_rep.json()["verification_status"] == "pending"
    assert r_rep.json()["verified_at"] is None
    assert not storage.has_object(old_key)


def test_production_storage_never_falls_back_to_memory() -> None:
    settings = get_settings()
    with patch.object(settings, "storage_backend", "disabled"):
        try:
            get_storage_backend()
            raise AssertionError("Expected StorageNotConfiguredError when disabled")
        except StorageNotConfiguredError:
            pass

    with (
        patch.object(settings, "storage_backend", "memory"),
        patch.object(settings, "environment", "production"),
    ):
        try:
            get_storage_backend()
            raise AssertionError("Expected StorageNotConfiguredError for memory in production")
        except StorageNotConfiguredError:
            pass
