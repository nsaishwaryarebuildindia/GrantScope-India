"""Tests for official source classification, announcement link discovery, and unchanged-page detection."""

from app.automation.discovery import (
    compute_listing_page_hash,
    discover_source_announcements,
    is_generic_homepage_source,
)
from app.automation.extractors import discover_announcement_links
from app.models.source import SourceRegistry
from app.seed_sources import VERIFIED_OFFICIAL_SOURCES


def test_seed_sources_classify_all_13_sources_safely() -> None:
    assert len(VERIFIED_OFFICIAL_SOURCES) == 16
    urls = [s["source_url"] for s in VERIFIED_OFFICIAL_SOURCES]
    assert len(urls) == len(set(urls))  # No duplicates

    for src in VERIFIED_OFFICIAL_SOURCES:
        assert src["is_trusted_source"] is False
        assert src["auto_publish_eligible"] is False
        cfg = src["monitoring_config"]
        assert isinstance(cfg, dict)
        assert "page_type" in cfg
        assert "is_opportunity_feed" in cfg

    by_url = {s["source_url"]: s["monitoring_config"] for s in VERIFIED_OFFICIAL_SOURCES}
    assert by_url["https://www.dst.gov.in/"]["known_limitation"] == "js_rendered_spa"
    assert by_url["https://coffeeboard.gov.in/subsidy/"]["known_limitation"] == "login_required"
    assert by_url["https://moef.gov.in/circulars"]["known_limitation"] == "currently_empty_upstream"
    assert by_url["https://www.tatatrusts.org/"]["is_opportunity_feed"] is False
    assert by_url["https://www.tatatrusts.org/join-us/opportunities-for-grantees"]["is_opportunity_feed"] is True


def test_discover_announcement_links_filters_off_domain_and_boilerplate() -> None:
    html = """
    <html><body>
      <main>
        <a href="/grants/education-call-2027">Call for Proposal: Education Grant 2027</a>
        <a href="/fellowship/rural-leaders-2027-28">Fellowship Opportunity 2027-28</a>
        <a href="/privacy-policy">Privacy Policy</a>
        <a href="/about-us">About Us</a>
        <a href="/login">Sign In</a>
        <a href="https://evil.example.com/grants/fake">External Grant Link</a>
        <a href="/uploads/notice_01.pdf">Tender Notice PDF</a>
      </main>
    </body></html>
    """
    links = discover_announcement_links(
        "https://www.tatatrusts.org/join-us/opportunities-for-grantees",
        html,
        max_links=5,
        approved_domains=["tatatrusts.org", "www.tatatrusts.org"],
    )
    urls = [item["url"] for item in links]
    assert urls == [
        "https://www.tatatrusts.org/grants/education-call-2027",
        "https://www.tatatrusts.org/fellowship/rural-leaders-2027-28",
    ]


def test_discover_source_announcements_unchanged_and_dst_spa_shell() -> None:
    tata = SourceRegistry(
        source_name="Tata Trusts — Opportunities for Grantees",
        source_url="https://www.tatatrusts.org/join-us/opportunities-for-grantees",
        source_type="foundation",
        monitoring_method="http_html",
        monitoring_frequency_minutes=720,
        is_active=True,
        monitoring_config={
            "page_type": "funding_announcements",
            "is_opportunity_feed": True,
            "approved_domains": ["tatatrusts.org", "www.tatatrusts.org"],
        },
    )
    assert is_generic_homepage_source(tata) is False

    html = """
    <html><body><main>
      <p>Current grant announcements for Indian NGOs and nonprofit partners in 2027.</p>
      <a href="/calls/clean-water-grant-2027">Clean Water Grant 2027</a>
      <a href="/docs/doc123.pdf">Call for Proposal Guidelines</a>
    </main></body></html>
    """
    first = discover_source_announcements(tata, html)
    assert first["status"] == "discovered"
    assert first["changed"] is True
    assert len(first["announcements"]) == 1
    assert first["pdf_links"] == ["https://www.tatatrusts.org/docs/doc123.pdf"]

    # Record hash -> second check reports unchanged cleanly
    tata.monitoring_config = {
        **tata.monitoring_config,
        "last_page_hash": first["content_hash"],
    }
    second = discover_source_announcements(tata, html)
    assert second["status"] == "unchanged"
    assert second["changed"] is False
    assert second["announcements"] == []

    # DST SPA shell handled honestly
    dst = SourceRegistry(
        source_name="Department of Science and Technology (DST)",
        source_url="https://www.dst.gov.in/",
        source_type="ministry",
        monitoring_method="http_html",
        monitoring_frequency_minutes=1440,
        is_active=True,
        monitoring_config={
            "page_type": "homepage",
            "is_opportunity_feed": False,
            "known_limitation": "js_rendered_spa",
        },
    )
    assert is_generic_homepage_source(dst) is True
    spa_res = discover_source_announcements(
        dst,
        '<html><body><div id="root"></div><noscript>Enable JavaScript</noscript></body></html>',
    )
    assert spa_res["status"] == "unextractable"
    assert spa_res["quality"] == "js_shell"
    assert spa_res["announcements"] == []
    assert compute_listing_page_hash("  Hello   World ") == compute_listing_page_hash("hello world")
