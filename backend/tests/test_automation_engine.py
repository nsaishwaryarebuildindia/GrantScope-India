"""Phase 1 & 2 tests: SSRF guard, robots.txt, HTML/RSS extraction, hashing, dedup, Mock AI & pipeline staging."""

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.automation.extractors import extract_html_document, parse_feed_items
from app.automation.gemini_adapter import GeminiAIProvider
from app.automation.hashing import compute_content_hash, title_similarity
from app.automation.mock_ai_provider import MockAIProvider
from app.automation.robots import can_fetch_from_robots_txt
from app.automation.runner import ingest_document_into_pipeline
from app.automation.security import UnsafeURLError, canonicalize_url, validate_safe_url
from app.models.opportunity import Opportunity
from app.seed import seed_taxonomy


def test_ssrf_protection_and_canonicalization() -> None:
    assert (
        canonicalize_url("HTTPS://Example.ORG/grants/?utm_source=test&id=42#top")
        == "https://example.org/grants?id=42"
    )
    for bad in (
        "file:///etc/passwd",
        "http://localhost/admin",
        "http://127.0.0.1:8000/health",
        "http://169.254.169.254/latest/meta-data",
        "http://10.0.0.1/internal",
        "http://192.168.1.5/router",
    ):
        with pytest.raises(UnsafeURLError):
            validate_safe_url(bad)

    with pytest.raises(UnsafeURLError):
        validate_safe_url("https://unapproved.example.com/a", approved_domains=["gov.in"])

    assert validate_safe_url("https://csr.ministry.gov.in/call", approved_domains=["gov.in"]).startswith("https://")


def test_robots_txt_evaluation() -> None:
    robots = """
    User-agent: *
    Disallow: /private/
    Allow: /grants/
    """
    assert can_fetch_from_robots_txt(robots, "https://example.org/grants/open", "GrantScopeIndiaBot/1.0") is True
    assert can_fetch_from_robots_txt(robots, "https://example.org/private/data", "GrantScopeIndiaBot/1.0") is False


def test_html_and_rss_extraction() -> None:
    html = """
    <html>
      <head>
        <title>Test Rural Livelihood CSR Call</title>
        <meta name="description" content="Proposal call for NGOs across India." />
      </head>
      <body>
        <h1>Test Rural Livelihood CSR Call</h1>
        <p>Funding up to INR 25 Lakhs. Deadline: 31-03-2027. Requires 12A, 80G and CSR-1.</p>
        <a href="/guidelines.pdf">Guidelines PDF</a>
        <script>alert('ignore me')</script>
      </body>
    </html>
    """
    doc = extract_html_document("https://example.org/calls/rural", html)
    assert doc.title == "Test Rural Livelihood CSR Call"
    assert "alert(" not in doc.text
    assert "https://example.org/guidelines.pdf" in doc.metadata["pdf_links"]

    rss = """<?xml version="1.0"?>
    <rss version="2.0"><channel><title>Test Feed</title>
      <item><title>Grant Notice</title><link>/notice-1</link><description>Test RSS grant</description></item>
    </channel></rss>"""
    items = parse_feed_items("src-1", "https://example.org/feed.xml", rss)
    assert len(items) == 1
    assert items[0].url == "https://example.org/notice-1"


def test_mock_ai_and_gemini_adapter_honesty() -> None:
    provider = MockAIProvider()
    assert provider.is_configured() is True
    res = provider.analyze_opportunity(
        "CSR Call for Proposal across India. Funding up to Rs. 50 Lakhs. Deadline: 15-05-2027. Requires 12A and CSR-1.",
        "https://example.org/csr-education",
    )
    assert res["is_funding_opportunity"] is True
    assert res["opportunity_type"] == "csr_funding"
    assert res["funding_amount_text"] is not None
    assert res["application_deadline_raw"] == "15-05-2027"
    assert res["geographic_eligibility"] == "Pan-India"

    gemini = GeminiAIProvider("", "gemini-2.5-flash")
    assert gemini.is_configured() is False
    with pytest.raises(RuntimeError, match="not configured"):
        gemini.analyze_opportunity("sample", "https://example.org")


def test_pipeline_stages_and_deduplicates_without_auto_publishing(db_session: Session) -> None:
    seed_taxonomy(db_session)
    html = """
    <html><head><title>Fixture Education CSR Grant</title></head>
    <body><p>CSR grant for education across India. Grant up to INR 10 Lakhs. Requires 12A, 80G, CSR-1.</p></body></html>
    """
    first = ingest_document_into_pipeline(
        db_session,
        source=None,
        url="https://example.org/fixture-edu-grant?utm_source=email",
        content_type="text/html",
        raw_content=html,
    )
    assert first["status"] == "staged"

    opp = db_session.scalar(select(Opportunity))
    assert opp is not None
    # Must NEVER auto-publish!
    assert opp.status == "needs_verification"
    assert opp.admin_approval_status == "pending"

    # Re-ingesting the same URL (even with different tracking params) is skipped as duplicate.
    second = ingest_document_into_pipeline(
        db_session,
        source=None,
        url="https://example.org/fixture-edu-grant?utm_campaign=social",
        content_type="text/html",
        raw_content=html,
    )
    assert second["status"] == "duplicate"
    assert title_similarity("Education CSR Grant", "Education CSR Grant") == 1.0
    assert compute_content_hash("A", "B") == compute_content_hash(" a ", " b ")
