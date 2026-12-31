"""Offline-safe announcement discovery and unchanged-page detection helpers.

Works on already-fetched HTML content without issuing external HTTP requests.
Distinguishes general homepages / directories / login portals from genuine
funding announcement listing pages.
"""

import hashlib
import re

from app.automation.extractors import (
    detect_html_extraction_quality,
    discover_announcement_links,
    extract_html_document,
    select_relevant_pdf_links,
)
from app.models.source import SourceRegistry

_NON_FEED_PAGE_TYPES = frozenset({"homepage", "scheme_directory", "subsidy_portal"})


def is_generic_homepage_source(source: SourceRegistry) -> bool:
    """Return True if a source is a broad homepage, directory, or login portal."""
    cfg = source.monitoring_config if isinstance(source.monitoring_config, dict) else {}
    if cfg.get("is_opportunity_feed") is False:
        return True
    page_type = str(cfg.get("page_type") or "").strip().lower()
    return page_type in _NON_FEED_PAGE_TYPES


def compute_listing_page_hash(content: str) -> str:
    """Deterministic SHA-256 hash of normalized listing content for unchanged detection."""
    normalized = re.sub(r"\s+", " ", (content or "").strip().lower())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def has_page_content_changed(source: SourceRegistry, content: str) -> tuple[bool, str]:
    """Compare content hash against `source.monitoring_config['last_page_hash']`."""
    new_hash = compute_listing_page_hash(content)
    cfg = source.monitoring_config if isinstance(source.monitoring_config, dict) else {}
    previous_hash = cfg.get("last_page_hash")
    if isinstance(previous_hash, str) and previous_hash == new_hash:
        return False, new_hash
    return True, new_hash


def discover_source_announcements(
    source: SourceRegistry,
    html_content: str,
    *,
    max_announcements: int = 5,
    max_pdfs: int = 2,
) -> dict[str, object]:
    """Inspect a listing page's HTML and return discovered links, PDFs, and change state."""
    cfg = source.monitoring_config if isinstance(source.monitoring_config, dict) else {}
    raw_allow = cfg.get("approved_domains")
    approved_domains = raw_allow if isinstance(raw_allow, list) else None

    doc = extract_html_document(source.source_url, html_content)
    quality = str(doc.metadata.get("extraction_quality") or "ok")
    if quality in {"js_shell", "login_required", "empty_content"}:
        return {
            "status": "unextractable",
            "quality": quality,
            "changed": False,
            "content_hash": None,
            "is_generic_source": is_generic_homepage_source(source),
            "announcements": [],
            "pdf_links": [],
        }

    changed, page_hash = has_page_content_changed(source, doc.text)
    if not changed:
        return {
            "status": "unchanged",
            "quality": quality,
            "changed": False,
            "content_hash": page_hash,
            "is_generic_source": is_generic_homepage_source(source),
            "announcements": [],
            "pdf_links": [],
        }

    announcements = discover_announcement_links(
        source.source_url,
        html_content,
        max_links=max_announcements,
        approved_domains=approved_domains,
    )
    pdf_links = select_relevant_pdf_links(
        source.source_url,
        doc.metadata.get("pdf_links") or [],
        max_pdfs=max_pdfs,
        pdf_labels=doc.metadata.get("pdf_labels") or {},
    )
    return {
        "status": "discovered",
        "quality": quality,
        "changed": True,
        "content_hash": page_hash,
        "is_generic_source": is_generic_homepage_source(source),
        "announcements": announcements,
        "pdf_links": pdf_links,
    }
