"""Final Audit tests: scheduler locking, real PDF extraction, missing-field honesty, NGO isolation, source delete, upload validation."""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.automation.extractors import extract_pdf_document
from app.automation.mock_ai_provider import MockAIProvider
from app.automation.scheduler import (
    acquire_source_lock,
    is_source_due,
    is_source_locked,
    release_source_lock,
    scheduler,
)
from app.core.security import hash_password
from app.models.automation import AdminUser, AutomationLog
from app.models.enums import AdminRole
from app.models.opportunity import Opportunity
from app.models.source import SourceRegistry


def _minimal_pdf_bytes(text: str) -> bytes:
    """Build a tiny valid PDF containing a single text stream (no external files)."""
    safe_text = text.replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({safe_text}) Tj ET".encode("latin1")
    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /Resources << /Font << /F1 4 0 R >> >> /MediaBox [0 0 612 792] /Contents 5 0 R >> endobj\n",
        b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
        f"5 0 obj << /Length {len(stream)} >> stream\n".encode("latin1") + stream + b"\nendstream endobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("latin1"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("latin1"))
    out.extend(
        f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin1")
    )
    return bytes(out)


def test_real_pdf_extraction_and_missing_fields_never_fabricated() -> None:
    pdf_bytes = _minimal_pdf_bytes("Grant notice for rural water stewardship. No deadline listed.")
    doc = extract_pdf_document("https://example.org/notice.pdf", pdf_bytes)
    assert doc.content_type == "application/pdf"
    assert doc.metadata["page_count"] == 1
    assert "rural water stewardship" in doc.text.lower()

    analysis = MockAIProvider().analyze_opportunity(doc.text, doc.url)
    assert analysis["is_funding_opportunity"] is True
    assert analysis["funding_amount_text"] is None
    assert analysis["application_deadline_raw"] is None
    assert "funding_amount" in analysis["needs_verification_fields"]
    assert "application_deadline" in analysis["needs_verification_fields"]


def test_scheduler_due_logic_and_concurrency_lock() -> None:
    sid = uuid4()
    assert is_source_locked(sid) is False
    assert acquire_source_lock(sid) is True
    assert acquire_source_lock(sid) is False
    assert is_source_locked(sid) is True
    release_source_lock(sid)
    assert is_source_locked(sid) is False

    now = datetime.now(timezone.utc)
    src = SourceRegistry(
        source_name="Test Source",
        source_url="https://example.org/s",
        monitoring_frequency_minutes=60,
        is_active=True,
        last_checked_at=None,
    )
    assert is_source_due(src, now) is True
    src.last_checked_at = now - timedelta(minutes=10)
    assert is_source_due(src, now) is False
    src.last_checked_at = now - timedelta(minutes=65)
    assert is_source_due(src, now) is True
    src.is_active = False
    assert is_source_due(src, now) is False

    status = scheduler.status()
    assert status["enabled"] is False
    assert status["running"] is False


def test_ngo_data_isolation_strictly_enforced(client: TestClient, db_session: Session) -> None:
    opp = Opportunity(
        slug="isolation-test-grant",
        title="Isolation Test Grant",
        original_source_url="https://example.org/iso",
        status="published",
        admin_approval_status="approved",
    )
    db_session.add(opp)
    db_session.commit()
    db_session.refresh(opp)

    from app.api.v1.ngo import _create_email_verification_token
    from app.models.ngo import NGOUser

    # Register NGO A, verify email & save opportunity + grab welcome notification id.
    reg_a = client.post(
        "/api/v1/ngo/register",
        json={
            "email": "ngoa@example.org",
            "full_name": "NGO A",
            "organisation_name": "Trust A",
            "password": "StrongPasswordA!123",
        },
    )
    assert reg_a.status_code == 201
    user_a = db_session.query(NGOUser).filter(NGOUser.email == "ngoa@example.org").first()
    assert user_a is not None
    assert client.post("/api/v1/ngo/verify-email", json={"token": _create_email_verification_token(user_a)}).status_code == 200
    notif_a_id = client.get("/api/v1/ngo/notifications").json()[0]["id"]
    assert client.post("/api/v1/ngo/saved", json={"opportunity_id": str(opp.id)}).status_code == 201
    assert client.post("/api/v1/ngo/applications", json={"opportunity_id": str(opp.id), "status": "interested"}).status_code == 200
    client.post("/api/v1/ngo/logout")

    # Register NGO B, verify email and confirm it cannot see or mutate NGO A's private records.
    reg_b = client.post(
        "/api/v1/ngo/register",
        json={
            "email": "ngob@example.org",
            "full_name": "NGO B",
            "organisation_name": "Trust B",
            "password": "StrongPasswordB!123",
        },
    )
    assert reg_b.status_code == 201
    user_b = db_session.query(NGOUser).filter(NGOUser.email == "ngob@example.org").first()
    assert user_b is not None
    assert client.post("/api/v1/ngo/verify-email", json={"token": _create_email_verification_token(user_b)}).status_code == 200
    assert client.get("/api/v1/ngo/saved").json() == []
    assert client.get("/api/v1/ngo/applications").json() == []
    assert client.delete(f"/api/v1/ngo/saved/{opp.id}").status_code == 404
    assert client.post(f"/api/v1/ngo/notifications/{notif_a_id}/read").status_code == 404


def test_admin_delete_source_corrections_and_pdf_validation(
    client: TestClient, db_session: Session
) -> None:
    admin = AdminUser(
        email="auditadmin@example.org",
        full_name="Audit Editor",
        hashed_password=hash_password("AuditAdminPass!1234"),
        role=AdminRole.EDITOR.value,
        is_active=True,
    )
    db_session.add(admin)
    db_session.commit()
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "auditadmin@example.org", "password": "AuditAdminPass!1234"},
        ).status_code
        == 200
    )

    # Create and delete source.
    src = client.post(
        "/api/v1/admin/sources",
        json={"source_name": "Temp Source", "source_url": "https://example.org/temp-source"},
    )
    assert src.status_code == 201
    src_id = src.json()["id"]
    assert client.delete(f"/api/v1/admin/sources/{src_id}").status_code == 200
    assert client.get(f"/api/v1/admin/sources/{src_id}").status_code == 404

    # Request corrections workflow.
    opp_res = client.post(
        "/api/v1/admin/opportunities",
        json={"title": "Audit Correction Grant", "original_source_url": "https://example.org/audit-opp"},
    )
    assert opp_res.status_code == 201
    opp_id = opp_res.json()["opportunity"]["id"]
    corr = client.post(
        f"/api/v1/admin/opportunities/{opp_id}/request-corrections",
        json={"notes": "Confirm official deadline PDF."},
    )
    assert corr.status_code == 200
    assert corr.json()["status"] == "changes_requested"

    # Reject non-PDF upload.
    bad_upload = client.post(
        "/api/v1/admin/automation/ingest-pdf",
        data={"url": "https://example.org/not-a-pdf"},
        files={"file": ("notes.txt", b"plain text", "text/plain")},
    )
    assert bad_upload.status_code == 400

    # Scheduler status endpoint works.
    sched_res = client.get("/api/v1/admin/automation/scheduler/status")
    assert sched_res.status_code == 200
    assert sched_res.json()["enabled"] is False

    events = set(db_session.scalars(select(AutomationLog.event_type)).all())
    assert {"source_delete", "opportunity_request_corrections"}.issubset(events)
