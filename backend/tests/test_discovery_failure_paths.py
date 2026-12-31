"""Reliability and failure-path regression tests for announcement discovery."""

from unittest.mock import MagicMock, patch

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.automation.runner import RobotsBlockedError, ingest_document_into_pipeline, run_source_check
from app.models.automation import AutomationLog
from app.models.enums import AdminApprovalStatus, OpportunityStatus, SourceCheckStatus
from app.models.opportunity import Opportunity
from app.models.source import SourceRegistry


def _fake_resp(url: str, html: str, *, status_code: int = 200) -> httpx.Response:
    r = MagicMock(spec=httpx.Response)
    r.status_code = status_code
    r.headers = {"content-type": "text/html"}
    r.text = html
    r.content = html.encode("utf-8")
    r.url = url
    r.raise_for_status = MagicMock()
    return r


def _make_listing_source(db: Session) -> SourceRegistry:
    src = SourceRegistry(
        source_name="Reliability Listing Source",
        source_url="https://foundation.example.org/grants",
        source_type="foundation",
        monitoring_method="http_html",
        monitoring_frequency_minutes=720,
        is_active=True,
        respects_robots_txt=True,
        monitoring_config={
            "page_type": "funding_announcements",
            "is_opportunity_feed": True,
            "approved_domains": ["foundation.example.org"],
        },
    )
    db.add(src)
    db.commit()
    db.refresh(src)
    return src


def test_partial_child_failure_marks_check_failed_skips_hash_and_retries_cleanly(
    db_session: Session,
) -> None:
    src = _make_listing_source(db_session)
    listing_html = """
    <html><body><main>
      <p>Open funding calls for Indian nonprofits in 2027.</p>
      <a href="/calls/good-grant-2027">Call for Proposal: Good Grant 2027</a>
      <a href="/calls/flaky-grant-2027">Call for Proposal: Flaky Grant 2027</a>
    </main></body></html>
    """
    good_html = """
    <html><head><title>Good Grant 2027</title></head><body><main>
      <p>Funding up to Rs. 25 lakh for registered Indian NGOs. Deadline: 30 June 2027.</p>
    </main></body></html>
    """
    flaky_html = """
    <html><head><title>Flaky Grant 2027</title></head><body><main>
      <p>Funding up to Rs. 15 lakh for rural education NGOs. Deadline: 31 July 2027.</p>
    </main></body></html>
    """

    flaky_attempts = {"count": 0}

    def _fetch_run1(_client, url, **_kw):
        if "good-grant-2027" in url:
            return _fake_resp(url, good_html), url
        if "flaky-grant-2027" in url:
            flaky_attempts["count"] += 1
            raise httpx.ConnectError("Transient connection failure")
        return _fake_resp(url, listing_html), url

    mock_ai = MagicMock()
    mock_ai.provider_name = "mock"
    mock_ai._model = "mock"

    def _analyze(text, url):
        if "good-grant-2027" in url:
            return {
                "is_funding_opportunity": True,
                "confidence": 0.9,
                "opportunity_type": "foundation_grant",
                "short_description": "Good grant 2027.",
                "needs_verification_fields": [],
                "verification_flags": [],
            }
        if "flaky-grant-2027" in url:
            return {
                "is_funding_opportunity": True,
                "confidence": 0.88,
                "opportunity_type": "foundation_grant",
                "short_description": "Flaky grant 2027.",
                "needs_verification_fields": [],
                "verification_flags": [],
            }
        return {"is_funding_opportunity": False, "confidence": 0.1, "opportunity_type": "other", "needs_verification_fields": [], "verification_flags": []}

    mock_ai.analyze_opportunity.side_effect = _analyze

    # Run 1: good child succeeds, flaky child fails
    with (
        patch("app.automation.runner.fetch_url_with_safe_redirects", side_effect=_fetch_run1),
        patch("app.automation.runner.validate_safe_url", side_effect=lambda u, **_kw: u),
        patch("app.automation.runner.get_ai_provider", return_value=mock_ai),
        patch("app.automation.retry.time.sleep"),
    ):
        c1 = run_source_check(db_session, src)

    assert c1.status == SourceCheckStatus.FAILED.value
    assert c1.items_new == 1
    assert c1.check_metadata["failed_count"] == 1
    assert c1.check_metadata["staged_count"] == 1
    assert "last_page_hash" not in src.monitoring_config
    assert src.consecutive_failures == 1
    assert src.last_successful_check_at is None
    assert len(db_session.scalars(select(Opportunity)).all()) == 1

    # Run 2: flaky child recovers; good child is deduplicated (not inserted twice!)
    def _fetch_run2(_client, url, **_kw):
        if "good-grant-2027" in url:
            return _fake_resp(url, good_html), url
        if "flaky-grant-2027" in url:
            return _fake_resp(url, flaky_html), url
        return _fake_resp(url, listing_html), url

    with (
        patch("app.automation.runner.fetch_url_with_safe_redirects", side_effect=_fetch_run2),
        patch("app.automation.runner.validate_safe_url", side_effect=lambda u, **_kw: u),
        patch("app.automation.runner.get_ai_provider", return_value=mock_ai),
    ):
        c2 = run_source_check(db_session, src)

    assert c2.status == SourceCheckStatus.SUCCESS.value
    assert c2.check_metadata["failed_count"] == 0
    assert "last_page_hash" in src.monitoring_config
    assert src.consecutive_failures == 0
    assert src.last_successful_check_at is not None

    opps = db_session.scalars(select(Opportunity)).all()
    assert len(opps) == 2
    assert all(o.status == OpportunityStatus.NEEDS_VERIFICATION.value for o in opps)
    assert all(o.admin_approval_status == AdminApprovalStatus.PENDING.value for o in opps)


def test_policy_blocked_child_is_skipped_without_endless_retries(db_session: Session) -> None:
    src = _make_listing_source(db_session)
    listing_html = """
    <html><body><main>
      <p>Open funding calls for Indian NGOs.</p>
      <a href="/calls/blocked-by-robots">Call for Proposal: Blocked Call</a>
      <a href="/calls/valid-grant">Call for Proposal: Valid Grant</a>
    </main></body></html>
    """
    valid_html = "<html><head><title>Valid Grant</title></head><body><main><p>Rs. 10 lakh grant for NGOs.</p></main></body></html>"

    def _fetch(_client, url, **_kw):
        if "blocked-by-robots" in url:
            raise RobotsBlockedError("Disallowed by robots.txt")
        if "valid-grant" in url:
            return _fake_resp(url, valid_html), url
        return _fake_resp(url, listing_html), url

    mock_ai = MagicMock()
    mock_ai.provider_name = "mock"
    mock_ai._model = "mock"
    mock_ai.analyze_opportunity.side_effect = [
        {"is_funding_opportunity": True, "confidence": 0.9, "opportunity_type": "foundation_grant", "short_description": "Valid.", "needs_verification_fields": [], "verification_flags": []},
        {"is_funding_opportunity": False, "confidence": 0.1, "opportunity_type": "other", "needs_verification_fields": [], "verification_flags": []},
    ]

    with (
        patch("app.automation.runner.fetch_url_with_safe_redirects", side_effect=_fetch),
        patch("app.automation.runner.validate_safe_url", side_effect=lambda u, **_kw: u),
        patch("app.automation.runner.get_ai_provider", return_value=mock_ai),
    ):
        chk = run_source_check(db_session, src)

    assert chk.status == SourceCheckStatus.SUCCESS.value
    assert chk.check_metadata["failed_count"] == 0
    assert chk.check_metadata["skipped_count"] >= 1
    assert chk.items_new == 1
    assert "last_page_hash" in src.monitoring_config
    assert (
        db_session.scalar(
            select(AutomationLog).where(AutomationLog.event_type == "announcement_blocked_by_policy")
        )
        is not None
    )


def test_gemini_timeout_creates_no_opportunity_and_never_publishes(db_session: Session) -> None:
    mock_ai = MagicMock()
    mock_ai.provider_name = "gemini"
    mock_ai._model = "gemini-3.5-flash-lite"
    mock_ai.analyze_opportunity.side_effect = httpx.TimeoutException("Gemini timed out")

    with patch("app.automation.runner.get_ai_provider", return_value=mock_ai):
        res = ingest_document_into_pipeline(
            db_session,
            source=None,
            url="https://foundation.example.org/calls/timeout-grant",
            content_type="text/html",
            raw_content="<html><head><title>Timeout Grant</title></head><body><main><p>Funding grant of Rs. 15 lakh per year for registered Indian NGOs working in education and rural development.</p></main></body></html>",
        )

    assert res["status"] == "failed"
    assert db_session.scalars(select(Opportunity)).all() == []
