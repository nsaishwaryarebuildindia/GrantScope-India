"""Idempotent seed script for verified, robots-permitted official Indian funding sources.

NOTE:
- Every URL below was live-verified for HTTP 200 and robots.txt permission on 2026-12-30.
- `is_trusted_source` and `auto_publish_eligible` remain False (admin approval required).
- Does NOT trigger extraction, enable the scheduler, or create any opportunities.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models.enums import MonitoringMethod, SourceType
from app.models.source import SourceRegistry

VERIFIED_OFFICIAL_SOURCES: list[dict[str, object]] = [
    {
        "source_name": "myScheme (Government of India)",
        "source_url": "https://www.myscheme.gov.in/",
        "source_type": SourceType.GRANT_PORTAL.value,
        "monitoring_method": MonitoringMethod.HTTP_HTML.value,
        "monitoring_frequency_minutes": 1440,
        "is_active": True,
        "is_trusted_source": False,
        "auto_publish_eligible": False,
        "respects_robots_txt": True,
        "monitoring_config": {
            "category_focus": "government-grants-schemes",
            "page_type": "scheme_directory",
            "is_opportunity_feed": False,
            "format": "html",
            "approved_domains": ["myscheme.gov.in", "www.myscheme.gov.in"],
            "verified_date": "2026-12-30",
        },
    },
    {
        "source_name": "Department of Science and Technology (DST)",
        "source_url": "https://www.dst.gov.in/",
        "source_type": SourceType.MINISTRY.value,
        "monitoring_method": MonitoringMethod.HTTP_HTML.value,
        "monitoring_frequency_minutes": 1440,
        "is_active": True,
        "is_trusted_source": False,
        "auto_publish_eligible": False,
        "respects_robots_txt": True,
        "monitoring_config": {
            "category_focus": "government-grants-schemes",
            "page_type": "homepage",
            "is_opportunity_feed": False,
            "known_limitation": "js_rendered_spa",
            "format": "html",
            "approved_domains": ["dst.gov.in", "www.dst.gov.in"],
            "verified_date": "2026-12-30",
        },
    },
    {
        "source_name": "Ministry of Environment, Forest and Climate Change (MoEFCC)",
        "source_url": "https://moef.gov.in/",
        "source_type": SourceType.MINISTRY.value,
        "monitoring_method": MonitoringMethod.HTTP_HTML.value,
        "monitoring_frequency_minutes": 1440,
        "is_active": True,
        "is_trusted_source": False,
        "auto_publish_eligible": False,
        "respects_robots_txt": True,
        "monitoring_config": {
            "category_focus": "environment-sustainability",
            "page_type": "homepage",
            "is_opportunity_feed": False,
            "format": "html",
            "approved_domains": ["moef.gov.in", "www.moef.gov.in"],
            "verified_date": "2026-12-30",
        },
    },
    {
        "source_name": "Coffee Board of India",
        "source_url": "https://coffeeboard.gov.in/",
        "source_type": SourceType.GOVT_WEBSITE.value,
        "monitoring_method": MonitoringMethod.HTTP_HTML.value,
        "monitoring_frequency_minutes": 1440,
        "is_active": True,
        "is_trusted_source": False,
        "auto_publish_eligible": False,
        "respects_robots_txt": True,
        "monitoring_config": {
            "category_focus": "coffee-board",
            "page_type": "homepage",
            "is_opportunity_feed": False,
            "format": "html",
            "approved_domains": ["coffeeboard.gov.in", "www.coffeeboard.gov.in"],
            "verified_date": "2026-12-30",
        },
    },
    {
        "source_name": "Tata Trusts",
        "source_url": "https://www.tatatrusts.org/",
        "source_type": SourceType.FOUNDATION.value,
        "monitoring_method": MonitoringMethod.HTTP_HTML.value,
        "monitoring_frequency_minutes": 1440,
        "is_active": True,
        "is_trusted_source": False,
        "auto_publish_eligible": False,
        "respects_robots_txt": True,
        "monitoring_config": {
            "category_focus": "ngo-foundation-grants",
            "page_type": "homepage",
            "is_opportunity_feed": False,
            "known_limitation": "sparse_homepage_content",
            "format": "html",
            "approved_domains": ["tatatrusts.org", "www.tatatrusts.org"],
            "verified_date": "2026-12-30",
        },
    },
    # --- Specific Announcement, Grant, Scheme & Tender Listing Pages (Step 3) ---
    {
        "source_name": "MoEFCC — Call for Proposal (CT Scheme)",
        "source_url": "https://moef.gov.in/call-for-proposal-under-ct-scheme",
        "source_type": SourceType.MINISTRY.value,
        "monitoring_method": MonitoringMethod.HTTP_HTML.value,
        "monitoring_frequency_minutes": 720,
        "is_active": True,
        "is_trusted_source": False,
        "auto_publish_eligible": False,
        "respects_robots_txt": True,
        "monitoring_config": {
            "category_focus": "environment-sustainability",
            "page_type": "call_for_proposals",
            "is_opportunity_feed": True,
            "format": "html",
            "approved_domains": ["moef.gov.in", "www.moef.gov.in"],
            "verified_date": "2026-12-30",
        },
    },
    {
        "source_name": "MoEFCC — Schemes & Programmes",
        "source_url": "https://moef.gov.in/schemes-and-programmes",
        "source_type": SourceType.MINISTRY.value,
        "monitoring_method": MonitoringMethod.HTTP_HTML.value,
        "monitoring_frequency_minutes": 1440,
        "is_active": True,
        "is_trusted_source": False,
        "auto_publish_eligible": False,
        "respects_robots_txt": True,
        "monitoring_config": {
            "category_focus": "environment-sustainability",
            "page_type": "schemes_listing",
            "is_opportunity_feed": True,
            "format": "html",
            "approved_domains": ["moef.gov.in", "www.moef.gov.in"],
            "verified_date": "2026-12-30",
        },
    },
    {
        "source_name": "MoEFCC — Circulars",
        "source_url": "https://moef.gov.in/circulars",
        "source_type": SourceType.MINISTRY.value,
        "monitoring_method": MonitoringMethod.HTTP_HTML.value,
        "monitoring_frequency_minutes": 720,
        "is_active": True,
        "is_trusted_source": False,
        "auto_publish_eligible": False,
        "respects_robots_txt": True,
        "monitoring_config": {
            "category_focus": "environment-sustainability",
            "page_type": "circulars_listing",
            "is_opportunity_feed": True,
            "known_limitation": "currently_empty_upstream",
            "format": "html",
            "approved_domains": ["moef.gov.in", "www.moef.gov.in"],
            "verified_date": "2026-12-30",
        },
    },
    {
        "source_name": "Coffee Board of India — Tenders",
        "source_url": "https://coffeeboard.gov.in/Tenders.aspx",
        "source_type": SourceType.GOVT_WEBSITE.value,
        "monitoring_method": MonitoringMethod.HTTP_HTML.value,
        "monitoring_frequency_minutes": 720,
        "is_active": True,
        "is_trusted_source": False,
        "auto_publish_eligible": False,
        "respects_robots_txt": True,
        "monitoring_config": {
            "category_focus": "coffee-board",
            "page_type": "tenders_listing",
            "is_opportunity_feed": True,
            "format": "html",
            "approved_domains": ["coffeeboard.gov.in", "www.coffeeboard.gov.in"],
            "verified_date": "2026-12-30",
        },
    },
    {
        "source_name": "Coffee Board of India — Subsidy Portal",
        "source_url": "https://coffeeboard.gov.in/subsidy/",
        "source_type": SourceType.GOVT_WEBSITE.value,
        "monitoring_method": MonitoringMethod.HTTP_HTML.value,
        "monitoring_frequency_minutes": 1440,
        "is_active": True,
        "is_trusted_source": False,
        "auto_publish_eligible": False,
        "respects_robots_txt": True,
        "monitoring_config": {
            "category_focus": "coffee-board",
            "page_type": "subsidy_portal",
            "is_opportunity_feed": False,
            "known_limitation": "login_required",
            "format": "html",
            "approved_domains": ["coffeeboard.gov.in", "www.coffeeboard.gov.in"],
            "verified_date": "2026-12-30",
        },
    },
    {
        "source_name": "Tata Trusts — Opportunities for Grantees",
        "source_url": "https://www.tatatrusts.org/join-us/opportunities-for-grantees",
        "source_type": SourceType.FOUNDATION.value,
        "monitoring_method": MonitoringMethod.HTTP_HTML.value,
        "monitoring_frequency_minutes": 720,
        "is_active": True,
        "is_trusted_source": False,
        "auto_publish_eligible": False,
        "respects_robots_txt": True,
        "monitoring_config": {
            "category_focus": "ngo-foundation-grants",
            "page_type": "funding_announcements",
            "is_opportunity_feed": True,
            "format": "html",
            "approved_domains": ["tatatrusts.org", "www.tatatrusts.org"],
            "verified_date": "2026-12-30",
        },
    },
    # --- Additional Explicitly Permitted Sources (Step 2 Audit) ---
    {
        "source_name": "Wipro Foundation",
        "source_url": "https://www.wiprofoundation.org/",
        "source_type": SourceType.FOUNDATION.value,
        "monitoring_method": MonitoringMethod.HTTP_HTML.value,
        "monitoring_frequency_minutes": 1440,
        "is_active": True,
        "is_trusted_source": False,
        "auto_publish_eligible": False,
        "respects_robots_txt": True,
        "monitoring_config": {
            "category_focus": "ngo-foundation-grants",
            "page_type": "homepage",
            "is_opportunity_feed": False,
            "format": "html",
            "approved_domains": ["wiprofoundation.org", "www.wiprofoundation.org"],
            "verified_date": "2026-12-30",
            "robots_status": "HTTP 200 ALLOW",
        },
    },
    {
        "source_name": "Wipro Foundation — Education Fellowship 2027-28",
        "source_url": "https://www.wiprofoundation.org/education_programs/wipro-education-fellowship-program/",
        "source_type": SourceType.FOUNDATION.value,
        "monitoring_method": MonitoringMethod.HTTP_HTML.value,
        "monitoring_frequency_minutes": 720,
        "is_active": True,
        "is_trusted_source": False,
        "auto_publish_eligible": False,
        "respects_robots_txt": True,
        "monitoring_config": {
            "category_focus": "skill-development-education",
            "page_type": "fellowship_announcement",
            "is_opportunity_feed": True,
            "format": "html",
            "approved_domains": ["wiprofoundation.org", "www.wiprofoundation.org"],
            "verified_date": "2026-12-30",
            "robots_status": "HTTP 200 ALLOW",
        },
    },
    # --- Additional Live-Verified Official Grant & Fellowship Feeds (2026-12-31) ---
    {
        "source_name": "BIRAC — Call for Proposals",
        "source_url": "https://birac.nic.in/cfp.php",
        "source_type": SourceType.GRANT_PORTAL.value,
        "monitoring_method": MonitoringMethod.HTTP_HTML.value,
        "monitoring_frequency_minutes": 720,
        "is_active": True,
        "is_trusted_source": False,
        "auto_publish_eligible": False,
        "respects_robots_txt": True,
        "monitoring_config": {
            "category_focus": "government-grants-schemes",
            "page_type": "funding_announcements",
            "is_opportunity_feed": True,
            "format": "html",
            "approved_domains": ["birac.nic.in", "www.birac.nic.in"],
            "verified_date": "2026-12-31",
            "robots_status": "HTTP 404 (no explicit disallow)",
        },
    },
    {
        "source_name": "ICSSR — Announcements",
        "source_url": "https://icssr.org/announcements",
        "source_type": SourceType.GRANT_PORTAL.value,
        "monitoring_method": MonitoringMethod.HTTP_HTML.value,
        "monitoring_frequency_minutes": 720,
        "is_active": True,
        "is_trusted_source": False,
        "auto_publish_eligible": False,
        "respects_robots_txt": True,
        "monitoring_config": {
            "category_focus": "government-grants-schemes",
            "page_type": "funding_announcements",
            "is_opportunity_feed": True,
            "format": "html",
            "approved_domains": ["icssr.org", "www.icssr.org"],
            "verified_date": "2026-12-31",
            "robots_status": "HTTP 404 (no explicit disallow)",
        },
    },
    {
        "source_name": "ICSSR — Research Projects",
        "source_url": "https://icssr.org/research-projects",
        "source_type": SourceType.GRANT_PORTAL.value,
        "monitoring_method": MonitoringMethod.HTTP_HTML.value,
        "monitoring_frequency_minutes": 1440,
        "is_active": True,
        "is_trusted_source": False,
        "auto_publish_eligible": False,
        "respects_robots_txt": True,
        "monitoring_config": {
            "category_focus": "government-grants-schemes",
            "page_type": "schemes_listing",
            "is_opportunity_feed": True,
            "format": "html",
            "approved_domains": ["icssr.org", "www.icssr.org"],
            "verified_date": "2026-12-31",
            "robots_status": "HTTP 404 (no explicit disallow)",
        },
    },
]


def seed_sources(db: Session) -> int:
    """Insert missing verified sources idempotently. Returns count added."""
    added = 0
    for item in VERIFIED_OFFICIAL_SOURCES:
        existing = db.scalar(
            select(SourceRegistry).where(SourceRegistry.source_url == item["source_url"])
        )
        if existing is None:
            db.add(SourceRegistry(**item))
            added += 1
    db.commit()
    return added


def main() -> None:
    with SessionLocal() as db:
        count = seed_sources(db)
        print(f"Source seed complete: {count} source(s) added.")


if __name__ == "__main__":
    main()
