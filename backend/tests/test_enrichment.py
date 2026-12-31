"""Focused tests for official application URL extraction, INR funding parsing, and financial year API flow."""

from decimal import Decimal
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.automation.enrichment import (
    extract_official_application_url,
    parse_indian_funding_amount,
)
from app.automation.runner import ingest_document_into_pipeline
from app.core.security import hash_password
from app.models.automation import AdminUser
from app.models.enums import AdminApprovalStatus, AdminRole, OpportunityStatus
from app.models.opportunity import Opportunity


def test_extract_official_application_url_and_rejects_bad_links() -> None:
    src = "https://www.wiprofoundation.org/education_programs/wipro-education-fellowship-program/"
    login_form = "https://www.wiprofoundation.org/wipro-foundation-education-fellowship-call-for-applications-2027-28/"

    # Preserves verified login-gated application link from Apply Now anchor.
    html_with_apply = f"""
    <html><body><main><article>
      <h1>Wipro Foundation Education Fellowship - Call For Applications 2027-28</h1>
      <a href="{login_form}">Apply Now</a>
      <a href="https://www.linkedin.com/company/wipro/">LinkedIn</a>
    </article></main></body></html>
    """
    assert extract_official_application_url(source_url=src, html_content=html_with_apply) == login_form

    # Never substitutes the source page URL itself.
    html_self = f'<html><body><main><a href="{src}">Apply Now</a></main></body></html>'
    assert extract_official_application_url(source_url=src, html_content=html_self) is None

    # Rejects unsafe / javascript / private IP / social URLs.
    html_bad = """
    <html><body><main>
      <a href="javascript:void(0)">Apply Now</a>
      <a href="http://127.0.0.1/admin">Apply Online</a>
      <a href="https://www.facebook.com/share">Apply Here</a>
    </main></body></html>
    """
    assert extract_official_application_url(source_url=src, html_content=html_bad) is None

    # Rejects ungrounded Gemini-hallucinated URL absent from page HTML.
    html_plain = "<html><body><main><p>Details coming soon.</p></main></body></html>"
    assert (
        extract_official_application_url(
            source_url=src,
            html_content=html_plain,
            gemini_candidate="https://invented.example.org/fake-apply",
        )
        is None
    )


def test_parse_indian_funding_amount_variants_and_uncertainty() -> None:
    # Wipro Fellowship annual per-fellow stipend (must NOT invent multiplied total).
    wipro_text = "approximately Rs 4.8 lakhs per year per fellow (up to 3 founding members per organization)"
    assert parse_indian_funding_amount(wipro_text) == (Decimal("480000.00"), Decimal("480000.00"))

    # Upper bound / max only
    assert parse_indian_funding_amount("Up to Rs. 25 lakh") == (None, Decimal("2500000.00"))

    # Lower bound / min only
    assert parse_indian_funding_amount("Minimum Rs. 10 lakh") == (Decimal("1000000.00"), None)

    # Ranges (crores & lakhs)
    assert parse_indian_funding_amount("₹1 crore – ₹3 crore") == (
        Decimal("10000000.00"),
        Decimal("30000000.00"),
    )
    assert parse_indian_funding_amount("Rs. 5-10 lakhs") == (
        Decimal("500000.00"),
        Decimal("1000000.00"),
    )

    # Indian comma-formatted rupees
    assert parse_indian_funding_amount("Grant of ₹10,00,000") == (
        Decimal("1000000.00"),
        Decimal("1000000.00"),
    )

    # Uncertain / vague / missing text -> NEVER fabricate numbers.
    assert parse_indian_funding_amount("Need-based funding as per proposal") == (None, None)
    assert parse_indian_funding_amount("As per budget") == (None, None)
    assert parse_indian_funding_amount("3 years duration") == (None, None)
    assert parse_indian_funding_amount(None) == (None, None)


def test_wipro_fellowship_end_to_end_pipeline_and_admin_api(
    client: TestClient, db_session: Session
) -> None:
    src_url = "https://www.wiprofoundation.org/education_programs/wipro-education-fellowship-program/"
    apply_url = "https://www.wiprofoundation.org/wipro-foundation-education-fellowship-call-for-applications-2027-28/"
    html = f"""
    <html>
      <head><title>Wipro Foundation Education Fellowship - Call For Applications 2027-28</title></head>
      <body>
        <main><article>
          <h1>Wipro Foundation Education Fellowship - Call For Applications 2027-28</h1>
          <p>Approximately Rs 4.8 lakhs per year per fellow (up to 3 founding members per organization).</p>
          <p>Early-stage CSOs (6 months to 3 years preferred) working in public school education.</p>
          <a href="{apply_url}">Apply Now</a>
        </article></main>
      </body>
    </html>
    """

    mock_ai = MagicMock()
    mock_ai.provider_name = "mock"
    mock_ai.analyze_opportunity.return_value = {
        "is_funding_opportunity": True,
        "confidence": 0.95,
        "provider": "gemini",
        "model": "gemini-3.5-flash-lite",
        "opportunity_type": "fellowship",
        "category_slug": "skill-development-education",
        "sector_slug": "education-literacy",
        "funding_amount_text": "approximately Rs 4.8 lakhs per year per fellow (up to 3 founding members per organization)",
        "official_application_url": apply_url,
        "announcement_date_raw": None,
        "opening_date_raw": None,
        "application_deadline_raw": None,
        "financial_year": "FY 2027-28",
        "eligible_applicants": "Early-stage Civil Society Organizations (CSOs) / founding members",
        "is_ngo_eligible": True,
        "registration_requirements": "Early-stage (6 months to 3 years preferred)",
        "geographic_eligibility": "India",
        "short_description": "Three-year fellowship supporting early-stage education CSOs in India.",
        "needs_verification_fields": ["application_deadline"],
        "verification_flags": ["Requires manual admin review before publishing."],
    }

    with patch("app.automation.runner.get_ai_provider", return_value=mock_ai):
        res = ingest_document_into_pipeline(
            db_session,
            source=None,
            url=src_url,
            content_type="text/html",
            raw_content=html,
            linked_pdf_fetcher=lambda _b, _l: [],
        )

    assert res["status"] == "staged"
    opp = db_session.scalar(select(Opportunity))
    assert opp is not None
    assert opp.status == OpportunityStatus.NEEDS_VERIFICATION.value
    assert opp.admin_approval_status == AdminApprovalStatus.PENDING.value
    assert opp.official_application_url == apply_url
    assert opp.funding_amount_min == Decimal("480000.00")
    assert opp.funding_amount_max == Decimal("480000.00")
    assert opp.application_deadline is None

    # Confirm Admin API exposes financial_year, official_application_url, and numeric bounds.
    admin = AdminUser(
        email="enrichadmin@example.org",
        full_name="Enrich Admin",
        hashed_password=hash_password("StrongEnrichPass!123"),
        role=AdminRole.SUPER_ADMIN.value,
        is_active=True,
    )
    db_session.add(admin)
    db_session.commit()
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "enrichadmin@example.org", "password": "StrongEnrichPass!123"},
        ).status_code
        == 200
    )

    detail = client.get(f"/api/v1/admin/opportunities/{opp.id}")
    assert detail.status_code == 200
    o = detail.json()["opportunity"]
    assert o["financial_year"] == "FY 2027-28"
    assert o["official_application_url"] == apply_url
    assert Decimal(str(o["funding_amount_min"])) == Decimal("480000.00")
    assert Decimal(str(o["funding_amount_max"])) == Decimal("480000.00")
    assert o["application_deadline"] is None
