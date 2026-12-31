"""Focused unit tests for SSRF-safe manual redirect handling in runner.py."""

import httpx
import pytest

from app.automation.runner import (
    MAX_REDIRECTS,
    RobotsBlockedError,
    fetch_url_with_safe_redirects,
)
from app.automation.security import UnsafeURLError


def _mock_client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=False)


def test_legitimate_trailing_slash_301_redirect_succeeds() -> None:
    seen: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(str(req.url))
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /\n")
        if req.url.path == "/education_programs/fellowship":
            return httpx.Response(
                301,
                headers={"Location": "https://www.wiprofoundation.org/education_programs/fellowship/"},
            )
        if req.url.path == "/education_programs/fellowship/":
            return httpx.Response(200, text="<html><body>Fellowship 2027-28</body></html>")
        return httpx.Response(404)

    with _mock_client(handler) as client:
        resp, final_url = fetch_url_with_safe_redirects(
            client,
            "https://www.wiprofoundation.org/education_programs/fellowship",
            approved_domains=["wiprofoundation.org", "www.wiprofoundation.org"],
            resolve_dns=False,
        )

    assert resp.status_code == 200
    assert final_url == "https://www.wiprofoundation.org/education_programs/fellowship/"
    assert "https://www.wiprofoundation.org/education_programs/fellowship/" in seen


def test_multiple_valid_redirects_succeed_within_limit() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /\n")
        if req.url.path == "/step1":
            return httpx.Response(301, headers={"Location": "/step2"})
        if req.url.path == "/step2":
            return httpx.Response(302, headers={"Location": "/final/"})
        return httpx.Response(200, text="OK")

    with _mock_client(handler) as client:
        resp, final_url = fetch_url_with_safe_redirects(
            client,
            "https://official.example.gov.in/step1",
            approved_domains=["official.example.gov.in"],
            resolve_dns=False,
        )

    assert resp.status_code == 200
    assert final_url == "https://official.example.gov.in/final/"


def test_redirect_limit_exceeded_fails_safely() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /\n")
        return httpx.Response(302, headers={"Location": f"{req.url.path}x"})

    with _mock_client(handler) as client:
        with pytest.raises(UnsafeURLError, match=f"Too many redirects \\(maximum {MAX_REDIRECTS}"):
            fetch_url_with_safe_redirects(
                client,
                "https://official.example.gov.in/loop",
                approved_domains=["official.example.gov.in"],
                resolve_dns=False,
            )


def test_redirect_to_private_ip_is_blocked() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /\n")
        return httpx.Response(302, headers={"Location": "http://169.254.169.254/latest/meta-data/"})

    with _mock_client(handler) as client:
        with pytest.raises(UnsafeURLError, match="Blocked private/reserved IP"):
            fetch_url_with_safe_redirects(
                client,
                "https://official.example.gov.in/start",
                resolve_dns=False,
            )


def test_redirect_to_disallowed_host_is_blocked() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /\n")
        return httpx.Response(301, headers={"Location": "https://evil.example.net/steal"})

    with _mock_client(handler) as client:
        with pytest.raises(UnsafeURLError, match="not in the approved domain list"):
            fetch_url_with_safe_redirects(
                client,
                "https://official.example.gov.in/start",
                approved_domains=["official.example.gov.in"],
                resolve_dns=False,
            )


def test_robots_txt_disallowing_redirect_target_is_blocked() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /private/\n")
        if req.url.path == "/public":
            return httpx.Response(302, headers={"Location": "/private/secret"})
        return httpx.Response(200, text="should never reach")

    with _mock_client(handler) as client:
        with pytest.raises(RobotsBlockedError):
            fetch_url_with_safe_redirects(
                client,
                "https://official.example.gov.in/public",
                approved_domains=["official.example.gov.in"],
                resolve_dns=False,
            )


def test_redirect_missing_location_header_fails_safely() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /\n")
        return httpx.Response(301)

    with _mock_client(handler) as client:
        with pytest.raises(UnsafeURLError, match="missing a Location header"):
            fetch_url_with_safe_redirects(
                client,
                "https://official.example.gov.in/bad-redirect",
                approved_domains=["official.example.gov.in"],
                resolve_dns=False,
            )
