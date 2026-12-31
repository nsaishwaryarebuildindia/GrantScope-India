"""Integration tests verifying retry execution inside run_source_check()."""

from unittest.mock import patch

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.automation.runner import run_source_check
from app.models.enums import SourceCheckStatus
from app.models.opportunity import Opportunity
from app.models.source import SourceRegistry

_FUNDING_HTML = """
<html><head><title>Integration Grant 2027</title></head>
<body><main><article>
  <h1>Integration Grant 2027</h1>
  <p>CSR funding grant call for proposals for NGOs registered under 12A and CSR-1.
  Funding up to Rs. 20 lakh. Deadline: 31 March 2027.</p>
</article></main></body></html>
"""


def _make_source(db: Session, url: str = "https://official.example.gov.in/grants/2027") -> SourceRegistry:
    src = SourceRegistry(
        source_name="Integration Test Ministry",
        source_url=url,
        is_active=True,
        respects_robots_txt=True,
        monitoring_config={"approved_domains": ["official.example.gov.in"]},
    )
    db.add(src)
    db.commit()
    db.refresh(src)
    return src


_REAL_HTTPX_CLIENT = httpx.Client


def _client_factory(handler):
    return lambda **kwargs: _REAL_HTTPX_CLIENT(
        transport=httpx.MockTransport(handler),
        follow_redirects=False,
    )


def test_transient_connect_error_then_success(db_session: Session) -> None:
    src = _make_source(db_session)
    calls = {"page": 0}

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /\n")
        calls["page"] += 1
        if calls["page"] == 1:
            raise httpx.ConnectError("transient drop")
        return httpx.Response(200, text=_FUNDING_HTML, headers={"content-type": "text/html"})

    with (
        patch("app.automation.runner.validate_safe_url", side_effect=lambda u, **kw: u),
        patch("app.automation.runner.httpx.Client", side_effect=_client_factory(handler)),
        patch("app.automation.retry.time.sleep"),
        patch("app.automation.runner._fetch_linked_pdfs", return_value=[]),
    ):
        chk = run_source_check(db_session, src)

    assert chk.status == SourceCheckStatus.SUCCESS.value
    assert chk.check_metadata["attempts"] == 2
    assert len(chk.check_metadata["retry_errors"]) == 1
    db_session.refresh(src)
    assert src.consecutive_failures == 0
    assert len(db_session.scalars(select(Opportunity)).all()) == 1


def test_all_retries_exhausted_marks_failed_and_creates_no_opportunity(db_session: Session) -> None:
    src = _make_source(db_session)
    calls = {"page": 0}

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /\n")
        calls["page"] += 1
        raise httpx.TimeoutException("always times out")

    with (
        patch("app.automation.runner.validate_safe_url", side_effect=lambda u, **kw: u),
        patch("app.automation.runner.httpx.Client", side_effect=_client_factory(handler)),
        patch("app.automation.retry.time.sleep"),
    ):
        chk = run_source_check(db_session, src)

    assert calls["page"] == 3
    assert chk.status == SourceCheckStatus.FAILED.value
    db_session.refresh(src)
    assert src.consecutive_failures == 1
    assert len(db_session.scalars(select(Opportunity)).all()) == 0


def test_http_429_with_retry_after_and_503_recover(db_session: Session) -> None:
    src_429 = _make_source(db_session, "https://official.example.gov.in/grants/429-test")
    calls = {"p": 0}
    recorded_sleeps: list[float] = []

    def handler_429(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /\n")
        calls["p"] += 1
        if calls["p"] == 1:
            return httpx.Response(429, headers={"Retry-After": "2"})
        return httpx.Response(200, text=_FUNDING_HTML, headers={"content-type": "text/html"})

    with (
        patch("app.automation.runner.validate_safe_url", side_effect=lambda u, **kw: u),
        patch("app.automation.runner.httpx.Client", side_effect=_client_factory(handler_429)),
        patch("app.automation.retry.time.sleep", side_effect=recorded_sleeps.append),
        patch("app.automation.runner._fetch_linked_pdfs", return_value=[]),
    ):
        chk = run_source_check(db_session, src_429)

    assert chk.status == SourceCheckStatus.SUCCESS.value
    assert chk.check_metadata["attempts"] == 2
    assert recorded_sleeps and recorded_sleeps[0] >= 2.0

    src_503 = _make_source(db_session, "https://official.example.gov.in/grants/503-test")
    calls_503 = {"p": 0}

    def handler_503(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /\n")
        calls_503["p"] += 1
        if calls_503["p"] == 1:
            return httpx.Response(503)
        return httpx.Response(200, text=_FUNDING_HTML, headers={"content-type": "text/html"})

    with (
        patch("app.automation.runner.validate_safe_url", side_effect=lambda u, **kw: u),
        patch("app.automation.runner.httpx.Client", side_effect=_client_factory(handler_503)),
        patch("app.automation.retry.time.sleep"),
        patch("app.automation.runner._fetch_linked_pdfs", return_value=[]),
    ):
        chk_503 = run_source_check(db_session, src_503)

    assert chk_503.status == SourceCheckStatus.SUCCESS.value
    assert chk_503.check_metadata["attempts"] == 2


def test_permanent_403_robots_denial_and_unsafe_redirect_never_retry(db_session: Session) -> None:
    # 1. Permanent HTTP 403 -> exactly 1 attempt.
    src_403 = _make_source(db_session, "https://official.example.gov.in/grants/403-test")
    calls_403 = {"p": 0}

    def handler_403(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /\n")
        calls_403["p"] += 1
        return httpx.Response(403)

    with (
        patch("app.automation.runner.validate_safe_url", side_effect=lambda u, **kw: u),
        patch("app.automation.runner.httpx.Client", side_effect=_client_factory(handler_403)),
        patch("app.automation.retry.time.sleep"),
    ):
        chk = run_source_check(db_session, src_403)

    assert calls_403["p"] == 1
    assert chk.status == SourceCheckStatus.FAILED.value

    # 2. robots.txt denial -> blocked_by_robots, never fetches target page.
    src_rob = _make_source(db_session, "https://official.example.gov.in/grants/blocked")
    calls_rob = {"p": 0}

    def handler_rob(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /grants/blocked\n")
        calls_rob["p"] += 1
        return httpx.Response(200, text=_FUNDING_HTML)

    with (
        patch("app.automation.runner.validate_safe_url", side_effect=lambda u, **kw: u),
        patch("app.automation.runner.httpx.Client", side_effect=_client_factory(handler_rob)),
    ):
        chk_rob = run_source_check(db_session, src_rob)

    assert calls_rob["p"] == 0
    assert chk_rob.status == SourceCheckStatus.BLOCKED_BY_ROBOTS.value

    # 3. Unsafe redirect to private IP -> exactly 1 attempt, blocked.
    src_redir = _make_source(db_session, "https://official.example.gov.in/grants/ssrf-redir")
    calls_redir = {"p": 0}

    def handler_redir(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /\n")
        calls_redir["p"] += 1
        return httpx.Response(302, headers={"Location": "http://169.254.169.254/latest/meta-data/"})

    with (
        patch("app.automation.runner.httpx.Client", side_effect=_client_factory(handler_redir)),
        patch("app.automation.security.socket.getaddrinfo", return_value=[(2, 1, 6, "", ("93.184.216.34", 0))]),
    ):
        chk_redir = run_source_check(db_session, src_redir)

    assert calls_redir["p"] == 1
    assert chk_redir.status == SourceCheckStatus.FAILED.value
