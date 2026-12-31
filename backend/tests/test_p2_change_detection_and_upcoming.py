"""P2 tests: announcement change detection, admin re-verification, source health, and upcoming status."""

from datetime import date, datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.automation.change_detection import compare_opportunity_fields, detect_corrigendum
from app.automation.freshness import FreshnessAssessment, india_today
from app.automation.runner import ingest_document_into_pipeline
from app.core.security import hash_password
from app.models.automation import AdminUser, AutomationLog, VerificationRecord
from app.models.enums import (
    AdminApprovalStatus,
    AdminRole,
    OpportunityStatus,
    VerificationDecision,
)
from app.models.opportunity import Opportunity
from app.models.source import SourceRegistry


def _create_admin(db: Session, email: str = "p2admin@example.org") -> AdminUser:
    admin = AdminUser(
        email=email,
        full_name="P2 Admin",
        hashed_password=hash_password("StrongP2Pass!123"),
        role=AdminRole.SUPER_ADMIN.value,
        is_active=True,
    )
    db.add(admin)
    db.commit()
    db.refresh(admin)
    return admin


def _create_source(db: Session, url: str = "https://official.example.gov.in/grants/call-2027") -> SourceRegistry:
    src = SourceRegistry(
        source_name="Official Example Ministry",
        source_url=url,
        is_active=True,
        respects_robots_txt=True,
    )
    db.add(src)
    db.commit()
    db.refresh(src)
    return src


def test_detect_deadline_extension_reduction_eligibility_pdf_and_corrigendum() -> None:
    existing = Opportunity(
        slug="test-cfp-2027",
        title="Climate Resilience Grant 2027",
        short_description="Initial grant summary.",
        eligible_applicants="Registered NGOs under 12A",
        application_deadline=date(2027, 3, 31),
        original_source_url="https://official.example.gov.in/cfp",
        raw_extracted_payload={"inspected_pdfs": ["https://official.example.gov.in/old.pdf"]},
    )

    # 1. Deadline extension + eligibility + new PDF + corrigendum
    ext_diff = compare_opportunity_fields(
        existing=existing,
        new_analysis={
            "eligible_applicants": "Registered NGOs under 12A, 80G and CSR-1",
            "funding_amount_text": "Up to Rs. 50 Lakh",
        },
        new_freshness=FreshnessAssessment(
            status="active",
            application_deadline=date(2027, 4, 30),
        ),
        new_pdf_links=[
            "https://official.example.gov.in/old.pdf",
            "https://official.example.gov.in/corrigendum-2027.pdf",
        ],
        combined_text="Corrigendum: Last date extended till 30 April 2027.",
        new_content_hash="hash-ext",
    )
    assert ext_diff["has_funding_changes"] is True
    assert ext_diff["deadline_change_type"] == "extended"
    assert ext_diff["corrigendum_detected"] is True
    assert "application_deadline" in ext_diff["changed_fields"]
    assert "eligible_applicants" in ext_diff["changed_fields"]
    assert "funding_amount_text" in ext_diff["changed_fields"]
    assert "https://official.example.gov.in/corrigendum-2027.pdf" in ext_diff["new_pdf_links"]

    # 2. Deadline reduction
    red_diff = compare_opportunity_fields(
        existing=existing,
        new_analysis={},
        new_freshness=FreshnessAssessment(
            status="active",
            application_deadline=date(2027, 3, 15),
        ),
        new_pdf_links=["https://official.example.gov.in/old.pdf"],
        combined_text="Revised deadline: 15 March 2027.",
        new_content_hash="hash-red",
    )
    assert red_diff["deadline_change_type"] == "reduced"
    assert red_diff["corrigendum_detected"] is True
    assert detect_corrigendum("Just a normal newsletter update.") is False


def test_pipeline_unchanged_vs_changed_and_preserves_published_record(
    client: TestClient, db_session: Session
) -> None:
    url = "https://official.example.gov.in/grants/solar-2027"
    source = _create_source(db_session, url=url)
    admin = _create_admin(db_session)

    html_v1 = """
    <html><head><title>Solar Rural Livelihood Grant 2027</title></head>
    <body><main>
      <p>Grant funding call for proposals for NGOs registered under 12A and CSR-1.
      Funding up to Rs. 25 lakh. Deadline: 31 March 2027.</p>
    </main></body></html>
    """
    first = ingest_document_into_pipeline(
        db_session,
        source=source,
        url=url,
        content_type="text/html",
        raw_content=html_v1,
        linked_pdf_fetcher=lambda _b, _l: [],
    )
    assert first["status"] == "staged"
    opp = db_session.scalar(select(Opportunity).where(Opportunity.canonical_url == url))
    assert opp is not None
    original_hash = opp.content_hash

    # Simulate an already-approved, published opportunity.
    opp.admin_approval_status = AdminApprovalStatus.APPROVED.value
    opp.status = OpportunityStatus.PUBLISHED.value
    opp.application_deadline = date(2027, 3, 31)
    opp.published_at = datetime.now(timezone.utc)
    db_session.commit()

    # Unchanged content -> normal duplicate skip.
    unchanged = ingest_document_into_pipeline(
        db_session,
        source=source,
        url=url,
        content_type="text/html",
        raw_content=html_v1,
        linked_pdf_fetcher=lambda _b, _l: [],
    )
    assert unchanged["status"] == "duplicate"
    assert unchanged["reason"] == "canonical_url_match"

    # Changed content with corrigendum & extended deadline.
    html_v2 = """
    <html><head><title>Solar Rural Livelihood Grant 2027</title></head>
    <body><main>
      <p>Corrigendum: Grant funding call for proposals for NGOs registered under 12A and CSR-1.
      Funding up to Rs. 25 lakh. Deadline extended till 30 April 2027.
      Last Date: 30 April 2027.</p>
    </main></body></html>
    """
    changed = ingest_document_into_pipeline(
        db_session,
        source=source,
        url=url,
        content_type="text/html",
        raw_content=html_v2,
        linked_pdf_fetcher=lambda _b, _l: [],
    )
    assert changed["status"] == "change_detected"
    assert changed["diff"]["corrigendum_detected"] is True
    assert changed["diff"]["deadline_change_type"] == "extended"

    # CRITICAL: Existing published record MUST remain completely unchanged before admin approval!
    db_session.refresh(opp)
    assert opp.status == OpportunityStatus.PUBLISHED.value
    assert opp.application_deadline == date(2027, 3, 31)
    assert opp.content_hash == original_hash

    # AutomationLog + VerificationRecord recorded.
    log_evt = db_session.scalar(
        select(AutomationLog).where(
            AutomationLog.opportunity_id == opp.id,
            AutomationLog.event_type == "content_change_detected",
        )
    )
    assert log_evt is not None

    pending_rec = db_session.scalar(
        select(VerificationRecord).where(
            VerificationRecord.opportunity_id == opp.id,
            VerificationRecord.decision == VerificationDecision.NEEDS_CHANGES.value,
        )
    )
    assert pending_rec is not None
    assert pending_rec.field_diff is not None
    assert pending_rec.field_diff["resolution"] == "pending"

    # Source monitoring metadata updated.
    db_session.refresh(source)
    assert source.monitoring_config.get("last_content_change_at") is not None

    # Login as admin and check source detail endpoint exposes last_content_change_at & needs_attention.
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": admin.email, "password": "StrongP2Pass!123"},
        ).status_code
        == 200
    )
    source.consecutive_failures = 3
    db_session.commit()
    src_resp = client.get(f"/api/v1/admin/sources/{source.id}")
    assert src_resp.status_code == 200
    assert src_resp.json()["last_content_change_at"] is not None
    assert src_resp.json()["needs_attention"] is True

    # Pending changes endpoint lists this opportunity before resolution.
    pending_list_resp = client.get("/api/v1/admin/changes/pending")
    assert pending_list_resp.status_code == 200
    assert len(pending_list_resp.json()) == 1
    assert pending_list_resp.json()[0]["opportunity_id"] == str(opp.id)
    assert pending_list_resp.json()[0]["original_values"]["application_deadline"] == "2027-03-31"

    # Dismissing a change leaves the original published record untouched.
    dismiss_resp = client.post(
        f"/api/v1/admin/opportunities/{opp.id}/dismiss-change",
        json={"reason": "Corrigendum refers to a different programme annex."},
    )
    assert dismiss_resp.status_code == 200
    db_session.refresh(opp)
    assert opp.application_deadline == date(2027, 3, 31)
    assert opp.content_hash == original_hash

    # After dismissal, it no longer appears in the pending changes list.
    after_dismiss_list = client.get("/api/v1/admin/changes/pending")
    assert after_dismiss_list.status_code == 200
    assert after_dismiss_list.json() == []

    # Trigger another detected change and explicitly APPROVE it as admin.
    html_v3 = """
    <html><head><title>Solar Rural Livelihood Grant 2027</title></head>
    <body><main>
      <p>Corrigendum: Grant funding call for proposals for NGOs registered under 12A and CSR-1.
      Funding up to Rs. 40 lakh. Deadline: 15 May 2027.</p>
    </main></body></html>
    """
    changed2 = ingest_document_into_pipeline(
        db_session,
        source=source,
        url=url,
        content_type="text/html",
        raw_content=html_v3,
        linked_pdf_fetcher=lambda _b, _l: [],
    )
    assert changed2["status"] == "change_detected"
    assert opp.application_deadline == date(2027, 3, 31)

    approve_resp = client.post(
        f"/api/v1/admin/opportunities/{opp.id}/approve-change",
        json={"notes": "Verified official corrigendum PDF.", "deadline_verified": True},
    )
    assert approve_resp.status_code == 200
    db_session.refresh(opp)
    assert opp.application_deadline == date(2027, 5, 15)
    assert opp.content_hash != original_hash
    assert opp.last_verified_at is not None


def test_upcoming_open_expired_and_unknown_filters(
    client: TestClient, db_session: Session
) -> None:
    today = india_today()
    past = today - timedelta(days=5)
    future_open = today + timedelta(days=20)
    future_dl = today + timedelta(days=60)

    db_session.add_all(
        [
            Opportunity(
                slug="opp-upcoming",
                title="Upcoming 2027 Call",
                status=OpportunityStatus.PUBLISHED.value,
                admin_approval_status=AdminApprovalStatus.APPROVED.value,
                opening_date=future_open,
                application_deadline=future_dl,
                published_at=datetime.now(timezone.utc),
                original_source_url="https://official.example.gov.in/upcoming",
            ),
            Opportunity(
                slug="opp-open",
                title="Currently Open Call",
                status=OpportunityStatus.PUBLISHED.value,
                admin_approval_status=AdminApprovalStatus.APPROVED.value,
                opening_date=past,
                application_deadline=future_dl,
                published_at=datetime.now(timezone.utc),
                original_source_url="https://official.example.gov.in/open",
            ),
            Opportunity(
                slug="opp-unknown",
                title="Unknown Dates Call",
                status=OpportunityStatus.PUBLISHED.value,
                admin_approval_status=AdminApprovalStatus.APPROVED.value,
                opening_date=None,
                application_deadline=None,
                published_at=datetime.now(timezone.utc),
                original_source_url="https://official.example.gov.in/unknown",
            ),
            Opportunity(
                slug="opp-expired",
                title="Expired Call",
                status=OpportunityStatus.EXPIRED.value,
                admin_approval_status=AdminApprovalStatus.APPROVED.value,
                opening_date=past - timedelta(days=30),
                application_deadline=past,
                published_at=datetime.now(timezone.utc),
                original_source_url="https://official.example.gov.in/expired",
            ),
        ]
    )
    db_session.commit()

    # Upcoming returns ONLY opportunities with explicit future opening_date.
    up_res = client.get("/api/v1/opportunities?status=upcoming")
    assert up_res.status_code == 200
    assert [i["slug"] for i in up_res.json()["items"]] == ["opp-upcoming"]
    assert up_res.json()["items"][0]["opening_date"] == future_open.isoformat()

    # Open returns currently open + unknown dates (NOT upcoming, NOT expired).
    open_res = client.get("/api/v1/opportunities?status=open")
    assert open_res.status_code == 200
    assert {i["slug"] for i in open_res.json()["items"]} == {"opp-open", "opp-unknown"}

    # Expired returns only expired.
    exp_res = client.get("/api/v1/opportunities?status=expired")
    assert exp_res.status_code == 200
    assert [i["slug"] for i in exp_res.json()["items"]] == ["opp-expired"]
