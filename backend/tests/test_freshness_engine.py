"""P0 Freshness & Validity Engine tests covering all required cases."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.automation.extractors import select_relevant_pdf_links
from app.automation.freshness import (
    assess_freshness,
    india_today,
    parse_financial_year,
    parse_indian_date,
)
from app.automation.runner import ingest_document_into_pipeline
from app.models.opportunity import Opportunity
from app.seed import seed_taxonomy

REF_TODAY = date(2026, 12, 30)


def test_parse_indian_date_formats() -> None:
    assert parse_indian_date("31st July 2016") == date(2016, 7, 31)
    assert parse_indian_date("31-07-2016") == date(2016, 7, 31)
    assert parse_indian_date("31/03/2027") == date(2027, 3, 31)
    assert parse_indian_date("2027-06-15") == date(2027, 6, 15)
    assert parse_indian_date("July 31, 2016") == date(2016, 7, 31)
    assert parse_indian_date(None) is None
    assert parse_indian_date("not a date") is None


def test_31_july_2016_deadline_is_expired() -> None:
    res = assess_freshness(
        application_deadline_raw="31st July 2016",
        financial_year_text="Financial Year 2016-17",
        reference_date=REF_TODAY,
    )
    assert res.status == "expired"
    assert res.application_deadline == date(2016, 7, 31)
    assert res.financial_year == "FY 2016-17"


def test_2027_deadline_is_active() -> None:
    res = assess_freshness(
        application_deadline_raw="31 March 2027",
        reference_date=REF_TODAY,
    )
    assert res.status == "active"
    assert res.application_deadline == date(2027, 3, 31)


def test_fy_2016_17_without_deadline_is_possibly_historical() -> None:
    assert parse_financial_year("Financial Year 2016-17") == (2016, 2017)
    res = assess_freshness(
        financial_year_text="Invites proposals for Financial Year 2016-17",
        reference_date=REF_TODAY,
    )
    assert res.status == "possibly_historical"
    assert res.application_deadline is None


def test_fy_2027_28_is_upcoming() -> None:
    assert parse_financial_year("FY 2027-28") == (2027, 2028)
    res = assess_freshness(
        financial_year_text="Proposals invited for FY 2027-28",
        reference_date=REF_TODAY,
    )
    assert res.status == "upcoming"
    assert res.financial_year == "FY 2027-28"

    # Implicit funding cycle range without literal "FY" prefix.
    res_cycle = assess_freshness(
        financial_year_text="Wipro Foundation Education Fellowship - Call For Applications 2027-28",
        reference_date=REF_TODAY,
    )
    assert res_cycle.status == "upcoming"
    assert res_cycle.financial_year == "FY 2027-28"


def test_upcoming_opportunity_via_opening_date() -> None:
    res = assess_freshness(
        opening_date_raw="15 January 2027",
        application_deadline_raw="28 February 2027",
        reference_date=REF_TODAY,
    )
    assert res.status == "upcoming"
    assert res.opening_date == date(2027, 1, 15)


def test_expired_opportunity() -> None:
    res = assess_freshness(
        application_deadline_raw="2026-11-01",
        reference_date=REF_TODAY,
    )
    assert res.status == "expired"


def test_missing_dates_return_unknown() -> None:
    res = assess_freshness(reference_date=REF_TODAY)
    assert res.status == "unknown"
    assert res.announcement_date is None
    assert res.opening_date is None
    assert res.application_deadline is None
    assert isinstance(india_today(), date)


def test_historical_pdf_without_confirmed_deadline_is_not_auto_expired() -> None:
    res = assess_freshness(
        source_url="https://moef.gov.in/uploads/2017/08/Call-For-Proposal.pdf",
        pdf_creation_date_raw="2016-05-12",
        reference_date=REF_TODAY,
    )
    assert res.status == "possibly_historical"
    assert res.application_deadline is None


def test_select_relevant_pdf_links_limits_to_two_same_domain() -> None:
    links = [
        "https://moef.gov.in/uploads/2021/09/National_cyber_security_policy-20131.pdf",
        "https://external.example.com/call-for-proposal.pdf",
        "https://moef.gov.in/uploads/2026/call-for-proposal-1.pdf",
        "https://moef.gov.in/uploads/2026/grant-guidelines-2.pdf",
        "https://moef.gov.in/uploads/2026/tender-notice-3.pdf",
    ]
    selected = select_relevant_pdf_links("https://moef.gov.in/page", links, max_pdfs=2)
    assert selected == [
        "https://moef.gov.in/uploads/2026/call-for-proposal-1.pdf",
        "https://moef.gov.in/uploads/2026/grant-guidelines-2.pdf",
    ]


def test_pipeline_uses_linked_pdf_deadline_absent_from_html(db_session: Session) -> None:
    seed_taxonomy(db_session)
    html = """
    <html>
      <head><title>Linked PDF Deadline Test Grant</title></head>
      <body>
        <p>CSR funding call for education.</p>
        <a href="/uploads/2027/call-for-proposal.pdf">Download Call PDF</a>
      </body>
    </html>
    """

    def fake_pdf_fetcher(base_url: str, pdf_links: list[str]) -> list[dict[str, object]]:
        assert any("call-for-proposal.pdf" in u for u in pdf_links)
        return [
            {
                "url": "https://example.org/uploads/2027/call-for-proposal.pdf",
                "text": "Funding up to INR 25 Lakhs. Deadline: 31 March 2027. Requires 12A and CSR-1.",
                "metadata": {"page_count": 1},
            }
        ]

    res = ingest_document_into_pipeline(
        db_session,
        source=None,
        url="https://example.org/calls/pdf-test",
        content_type="text/html",
        raw_content=html,
        linked_pdf_fetcher=fake_pdf_fetcher,
    )
    assert res["status"] == "staged"
    opp = db_session.scalar(select(Opportunity))
    assert opp is not None
    # Persisted deadline came from the linked PDF, NOT the HTML page!
    assert opp.application_deadline == date(2027, 3, 31)
    assert opp.status == "needs_verification"
    assert opp.admin_approval_status == "pending"
    assert opp.raw_extracted_payload["freshness_status"] == "active"
