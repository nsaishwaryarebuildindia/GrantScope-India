"""Tests for Task 3 source extraction improvements: PDF label discovery, quality gating, and check failure propagation."""

from unittest.mock import MagicMock, patch

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.automation.extractors import (
    detect_html_extraction_quality,
    extract_html_document,
    select_relevant_pdf_links,
)
from app.automation.runner import ingest_document_into_pipeline, run_source_check
from app.models.automation import AutomationLog
from app.models.enums import SourceCheckStatus
from app.models.opportunity import Opportunity
from app.models.source import SourceRegistry


def test_opaque_pdf_filename_discovered_via_anchor_label() -> None:
    html = """
    <html><head><title>Coffee Board Tenders</title></head>
    <body>
      <form id="form1">
        <table>
          <tr><td><a href="/uploads/doc_99812.pdf">NIT / Tender Notice for Quality Lab</a></td></tr>
          <tr><td><a href="/uploads/doc_44100.pdf">Corrigendum Extension 2027</a></td></tr>
          <tr><td><a href="/uploads/privacy.pdf">Privacy Policy</a></td></tr>
        </table>
      </form>
    </body></html>
    """
    doc = extract_html_document("https://coffeeboard.gov.in/Tenders.aspx", html)
    assert doc.metadata["extraction_quality"] == "ok"
    selected = select_relevant_pdf_links(
        "https://coffeeboard.gov.in/Tenders.aspx",
        doc.metadata["pdf_links"],
        pdf_labels=doc.metadata["pdf_labels"],
        max_pdfs=2,
    )
    assert selected == [
        "https://coffeeboard.gov.in/uploads/doc_99812.pdf",
        "https://coffeeboard.gov.in/uploads/doc_44100.pdf",
    ]


def test_detect_html_quality_and_skip_unextractable_without_ai_or_fake_opps(
    db_session: Session,
) -> None:
    spa_html = '<html><head><title>DST</title></head><body><div id="root"></div><noscript>Enable JavaScript</noscript></body></html>'
    login_html = '<html><head><title>Subsidy Portal</title></head><body><form><label>User</label><input type="text"/><input type="password"/></form></body></html>'
    empty_html = '<html><head><title>Circulars</title></head><body><main><p>No data.</p></main></body></html>'

    assert detect_html_extraction_quality(spa_html, "") == "js_shell"
    assert detect_html_extraction_quality(login_html, "User") == "login_required"
    assert detect_html_extraction_quality(empty_html, "No data.") == "empty_content"

    with patch("app.automation.runner.get_ai_provider") as mock_ai:
        res_spa = ingest_document_into_pipeline(
            db_session,
            source=None,
            url="https://www.dst.gov.in/",
            content_type="text/html",
            raw_content=spa_html,
        )
        res_login = ingest_document_into_pipeline(
            db_session,
            source=None,
            url="https://coffeeboard.gov.in/subsidy/",
            content_type="text/html",
            raw_content=login_html,
        )
        res_empty = ingest_document_into_pipeline(
            db_session,
            source=None,
            url="https://moef.gov.in/circulars",
            content_type="text/html",
            raw_content=empty_html,
        )

        mock_ai.assert_not_called()

    assert res_spa["status"] == "skipped_unextractable" and res_spa["reason"] == "js_shell"
    assert res_login["status"] == "skipped_unextractable" and res_login["reason"] == "login_required"
    assert res_empty["status"] == "skipped_unextractable" and res_empty["reason"] == "empty_content"
    assert db_session.scalars(select(Opportunity)).all() == []
    logs = db_session.scalars(
        select(AutomationLog).where(AutomationLog.event_type == "unextractable_source_page")
    ).all()
    assert len(logs) == 3


def test_run_source_check_propagates_ingestion_failure_and_approved_domains(
    db_session: Session,
) -> None:
    src = SourceRegistry(
        source_name="Example Govt Source",
        source_url="https://example.gov.in/calls",
        source_type="ministry",
        monitoring_method="http_html",
        monitoring_frequency_minutes=720,
        is_active=True,
        respects_robots_txt=True,
        monitoring_config={"approved_domains": ["example.gov.in"]},
    )
    db_session.add(src)
    db_session.commit()
    db_session.refresh(src)

    fake_resp = MagicMock(spec=httpx.Response)
    fake_resp.status_code = 200
    fake_resp.headers = {"content-type": "text/html"}
    fake_resp.text = "<html><head><title>Calls</title></head><body><main>Official call content here for testing.</main></body></html>"
    fake_resp.raise_for_status = MagicMock()

    with (
        patch(
            "app.automation.runner.fetch_url_with_safe_redirects",
            return_value=(fake_resp, "https://example.gov.in/calls"),
        ),
        patch(
            "app.automation.runner.validate_safe_url",
            return_value="https://example.gov.in/calls",
        ),
        patch(
            "app.automation.runner.ingest_document_into_pipeline",
            return_value={"status": "failed", "error": "Simulated AI outage"},
        ) as mock_ingest,
    ):
        check = run_source_check(db_session, src)

    assert check.status == SourceCheckStatus.FAILED.value
    assert "Simulated AI outage" in (check.error_message or "")
    db_session.refresh(src)
    assert src.consecutive_failures == 1
    assert src.last_successful_check_at is None
    assert mock_ingest.call_args.kwargs.get("approved_domains") == ["example.gov.in"]


def test_gemini_adapter_sanitizes_invalid_slugs_types_and_confidence() -> None:
    from app.automation.gemini_adapter import GeminiAIProvider

    provider = GeminiAIProvider(api_key="test-key", model="gemini-3.5-flash-lite")
    fake_json = {
        "is_funding_opportunity": True,
        "confidence": 1.8,
        "opportunity_type": "invented_type",
        "category_slug": "non-existent-category",
        "sector_slug": "non-existent-sector",
        "funding_amount_text": None,
        "official_application_url": None,
    }
    import json

    fake_resp = MagicMock()
    fake_resp.raise_for_status = MagicMock()
    fake_resp.json.return_value = {
        "candidates": [{"content": {"parts": [{"text": json.dumps(fake_json)}]}}]
    }

    with patch("app.automation.gemini_adapter.httpx.Client") as mock_client:
        mock_client.return_value.__enter__.return_value.post.return_value = fake_resp
        result = provider.analyze_opportunity("Sample grant text", "https://example.org/grant")

    assert result["confidence"] == 1.0
    assert result["opportunity_type"] == "other"
    assert result["category_slug"] is None
    assert result["sector_slug"] is None


def test_atom_feed_parser_deduplicates_matching_entries() -> None:
    from app.automation.extractors import parse_feed_items

    atom_xml = """<?xml version="1.0" encoding="utf-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <title>Test Feed</title>
      <entry>
        <title>Grant Call 2027</title>
        <link href="https://example.gov.in/call-2027"/>
        <summary>Funding opportunity</summary>
      </entry>
      <entry>
        <title>Grant Call 2027 Duplicate</title>
        <link href="https://example.gov.in/call-2027"/>
        <summary>Duplicate link</summary>
      </entry>
    </feed>"""
    items = parse_feed_items("src-1", "https://example.gov.in/feed.xml", atom_xml)
    assert len(items) == 1
    assert items[0].url == "https://example.gov.in/call-2027"


def test_moefcc_yojana_guidlines_pdf_and_header_nav_exclusion() -> None:
    from app.automation.extractors import discover_announcement_links

    selected = select_relevant_pdf_links(
        "https://moef.gov.in/schemes-and-programmes",
        ["https://moef.gov.in/uploads/2017/06/Implementation-Guidlines-Nager-Van-Yojana.pdf"],
        max_pdfs=2,
    )
    assert selected == [
        "https://moef.gov.in/uploads/2017/06/Implementation-Guidlines-Nager-Van-Yojana.pdf"
    ]

    html = """
    <html><body>
      <header><a href="/explore/individual-grants">Individual Grants</a></header>
      <div class="content">
        <a href="/calls/ngo-grant-2027">Open NGO Grant Call 2027</a>
      </div>
    </body></html>
    """
    links = discover_announcement_links("https://www.tatatrusts.org/join-us/opportunities-for-grantees", html)
    assert [l["url"] for l in links] == ["https://www.tatatrusts.org/calls/ngo-grant-2027"]


