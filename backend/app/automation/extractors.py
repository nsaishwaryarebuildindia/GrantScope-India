"""Real HTML, RSS/Atom, and PDF extraction utilities."""

import io
import re
import xml.etree.ElementTree as ET
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
from pypdf import PdfReader

from app.automation.base import DiscoveredItem, ExtractedDocument


RELEVANT_PDF_KEYWORDS = (
    "proposal",
    "grant",
    "call",
    "tender",
    "scheme",
    "corrigendum",
    "notice",
    "circular",
    "rfp",
    "rfq",
    "eoi",
    "expression",
    "nit",
    "bid",
    "procurement",
    "application",
    "guideline",
    "guidline",
    "yojana",
    "funding",
    "fellowship",
    "subsidy",
    "extension",
    "advertisement",
    "notification",
    "csr",
)
IGNORED_PDF_KEYWORDS = (
    "cyber_security",
    "compliance_statement",
    "privacy",
    "accessibility",
    "sitemap",
    "terms",
    "gigw",
)


def select_relevant_pdf_links(
    base_url: str,
    pdf_links: list[str],
    *,
    max_pdfs: int = 2,
    pdf_labels: dict[str, str] | None = None,
) -> list[str]:
    """Return up to max_pdfs same-domain PDF links relevant to funding/announcements.

    Checks both the PDF URL and its anchor label text (when provided) so legacy
    portals with opaque filenames (e.g., `doc1234.pdf` labelled "Tender Notice")
    are discovered accurately.
    """
    base_host = (urlparse(base_url).hostname or "").lower().removeprefix("www.")
    if not base_host or max_pdfs <= 0:
        return []

    label_map = pdf_labels or {}
    selected: list[str] = []
    seen: set[str] = set()
    for link in pdf_links:
        clean = link.strip()
        if not clean or clean in seen:
            continue
        link_host = (urlparse(clean).hostname or "").lower().removeprefix("www.")
        if link_host != base_host:
            continue
        low_url = clean.lower()
        low_label = (label_map.get(clean) or "").lower()
        combined = f"{low_url} {low_label}"
        if any(bad in low_url for bad in IGNORED_PDF_KEYWORDS):
            continue
        if any(kw in combined for kw in RELEVANT_PDF_KEYWORDS):
            seen.add(clean)
            selected.append(clean)
            if len(selected) >= max_pdfs:
                break
    return selected


def detect_html_extraction_quality(
    html_content: str,
    clean_text: str,
) -> str:
    """Classify HTML extractability honestly without guessing missing content.

    Returns one of: `"ok"`, `"js_shell"`, `"login_required"`, `"empty_content"`.
    """
    low_html = html_content.lower()
    text_len = len(clean_text.strip())

    # SPA / client-rendered shell (e.g. DST React/Angular app with empty #root/#app)
    has_spa_mount = any(
        marker in low_html
        for marker in ('id="root"', "id='root'", 'id="app"', "id='app'", "id=\"__next\"", "enable javascript")
    )
    if text_len < 120 and has_spa_mount:
        return "js_shell"

    # Login-gated portal with sparse public content (e.g. Coffee Board Subsidy Portal)
    if text_len < 600 and 'type="password"' in low_html:
        return "login_required"
    if text_len < 600 and "type='password'" in low_html:
        return "login_required"

    if text_len < 40:
        return "empty_content"

    return "ok"


# Do NOT strip <form>: legacy Indian government ASP.NET WebForms portals wrap
# the entire page body (announcements, tenders, PDF links) inside <form>.
_BOILERPLATE_TAGS = ("script", "style", "noscript", "svg", "iframe")
_CHROME_TAGS = ("nav", "header", "footer", "aside")
_CHROME_ROLES = {"navigation", "banner", "contentinfo", "complementary"}


def _collect_links(root: BeautifulSoup, base_url: str) -> tuple[list[str], list[str], dict[str, str]]:
    links: list[str] = []
    pdf_links: list[str] = []
    pdf_labels: dict[str, str] = {}
    seen: set[str] = set()
    for a in root.find_all("a", href=True):
        href = str(a["href"]).strip()
        if not href or href.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue
        absolute = urljoin(base_url, href)
        if absolute not in seen:
            seen.add(absolute)
            links.append(absolute)
            if ".pdf" in absolute.lower():
                pdf_links.append(absolute)
                label = " ".join(a.get_text(" ", strip=True).split())
                if label:
                    pdf_labels[absolute] = label[:200]
    return links, pdf_links, pdf_labels


def extract_html_document(url: str, html_content: str) -> ExtractedDocument:
    """Extract clean announcement text, title, metadata, and relevant links from an HTML page."""
    soup = BeautifulSoup(html_content, "html.parser")

    # Capture document title and metadata before removing chrome/boilerplate tags.
    title: str | None = None
    if soup.title and soup.title.string:
        title = soup.title.string.strip() or None

    metadata: dict[str, str] = {}
    for meta in soup.find_all("meta"):
        name = (meta.get("name") or meta.get("property") or "").strip().lower()
        content = (meta.get("content") or "").strip()
        if name in {"description", "og:description", "og:title", "author", "article:published_time"} and content:
            metadata[name] = content

    if not title and "og:title" in metadata:
        title = metadata["og:title"]

    for tag in soup(list(_BOILERPLATE_TAGS)):
        tag.decompose()

    # Prefer <main> or <article> when it contains meaningful content.
    content_root = None
    for selector in ("main", "article"):
        candidate = soup.find(selector)
        if candidate is not None and len(candidate.get_text(" ", strip=True)) >= 40:
            content_root = candidate
            break

    if content_root is not None:
        # Remove nested navigation, sidebars, and footers inside content root,
        # while preserving an internal <header> that often holds the announcement title/date.
        for tag in content_root(["nav", "aside", "footer"]):
            tag.decompose()
        for el in content_root.find_all(attrs={"role": True}):
            if str(el.get("role") or "").strip().lower() in {"navigation", "complementary", "contentinfo"}:
                el.decompose()
    else:
        content_root = soup.body if soup.body is not None else soup
        for tag in content_root(list(_CHROME_TAGS)):
            tag.decompose()
        for el in content_root.find_all(attrs={"role": True}):
            if str(el.get("role") or "").strip().lower() in _CHROME_ROLES:
                el.decompose()

    links, pdf_links, pdf_labels = _collect_links(content_root, url)
    if not pdf_links:
        # Fallback to scanning remaining non-chrome body links if content root had no PDFs.
        fallback_soup = BeautifulSoup(html_content, "html.parser")
        for tag in fallback_soup(list(_BOILERPLATE_TAGS) + list(_CHROME_TAGS)):
            tag.decompose()
        for el in fallback_soup.find_all(attrs={"role": True}):
            if str(el.get("role") or "").strip().lower() in _CHROME_ROLES:
                el.decompose()
        _, pdf_links, pdf_labels = _collect_links(fallback_soup, url)

    raw_text = content_root.get_text(separator="\n")
    clean_lines = [re.sub(r"\s+", " ", line).strip() for line in raw_text.splitlines()]
    clean_text = "\n".join(line for line in clean_lines if line)
    quality = detect_html_extraction_quality(html_content, clean_text)

    return ExtractedDocument(
        url=url,
        content_type="text/html",
        text=clean_text,
        title=title,
        links=links[:200],
        metadata={
            **metadata,
            "pdf_links": pdf_links[:50],
            "pdf_labels": pdf_labels,
            "extraction_quality": quality,
        },
    )


def extract_pdf_document(url: str, pdf_bytes: bytes) -> ExtractedDocument:
    """Extract text and document metadata from raw PDF bytes."""
    reader = PdfReader(io.BytesIO(pdf_bytes))
    pages_text: list[str] = []
    for page in reader.pages[:50]:
        page_text = page.extract_text() or ""
        if page_text.strip():
            pages_text.append(page_text.strip())

    meta = reader.metadata or {}
    metadata: dict[str, object] = {
        "page_count": len(reader.pages),
        "title": str(meta.title).strip() if getattr(meta, "title", None) else None,
        "author": str(meta.author).strip() if getattr(meta, "author", None) else None,
        "subject": str(meta.subject).strip() if getattr(meta, "subject", None) else None,
        "creation_date": str(meta.creation_date).strip() if getattr(meta, "creation_date", None) else None,
    }
    title = str(metadata["title"]) if metadata.get("title") else None

    return ExtractedDocument(
        url=url,
        content_type="application/pdf",
        text="\n\n".join(pages_text),
        title=title,
        links=[],
        metadata=metadata,
    )


def parse_feed_items(source_id: str, feed_url: str, xml_content: str) -> list[DiscoveredItem]:
    """Parse RSS 2.0 or Atom XML feed into DiscoveredItem objects."""
    root = ET.fromstring(xml_content)
    items: list[DiscoveredItem] = []

    # RSS 2.0 <item>
    for item in root.findall(".//item"):
        title = (item.findtext("title") or "").strip() or None
        link = (item.findtext("link") or "").strip()
        summary = (item.findtext("description") or "").strip() or None
        pub_date = (item.findtext("pubDate") or "").strip() or None
        if link:
            items.append(
                DiscoveredItem(
                    source_id=source_id,
                    url=urljoin(feed_url, link),
                    title=title,
                    summary=summary,
                    raw_metadata={"feed_pub_date": pub_date, "format": "rss"},
                )
            )

    # Atom <entry>
    if not items:
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        seen_links: set[str] = set()
        for entry in root.findall(".//atom:entry", ns) + root.findall(".//entry"):
            title = (
                entry.findtext("atom:title", default="", namespaces=ns)
                or entry.findtext("title")
                or ""
            ).strip() or None
            link_el = entry.find("atom:link", ns)
            if link_el is None:
                link_el = entry.find("link")
            link = (link_el.get("href") if link_el is not None else "") or ""
            summary = (
                entry.findtext("atom:summary", default="", namespaces=ns)
                or entry.findtext("summary")
                or ""
            ).strip() or None
            if link.strip():
                abs_link = urljoin(feed_url, link.strip())
                if abs_link in seen_links:
                    continue
                seen_links.add(abs_link)
                items.append(
                    DiscoveredItem(
                        source_id=source_id,
                        url=abs_link,
                        title=title,
                        summary=summary,
                        raw_metadata={"format": "atom"},
                    )
                )

    if len(items) == 0:
        pass
    return items


_ANNOUNCEMENT_KEYWORDS = (
    "call for proposal",
    "call for application",
    "call-for-proposal",
    "call-for-application",
    "fellowship",
    "grant",
    "scholarship",
    "funding",
    "csr",
    "scheme",
    "tender",
    "rfp",
    "rfq",
    "eoi",
    "expression of interest",
    "opportunity",
    "grantee",
    "subsidy",
    "nit",
)
_IGNORED_ANNOUNCEMENT_PARTS = (
    "/privacy",
    "/terms",
    "/contact",
    "/about",
    "/careers",
    "/login",
    "/logout",
    "/sign-in",
    "/signin",
    "/accessibility",
    "/sitemap",
    "/faq",
    "/gallery",
    "/cookie",
    "facebook.com",
    "twitter.com",
    "x.com",
    "linkedin.com",
    "youtube.com",
    "instagram.com",
)


def discover_announcement_links(
    base_url: str,
    html_content: str,
    *,
    max_links: int = 5,
    approved_domains: list[str] | None = None,
) -> list[dict[str, str]]:
    """Discover same-domain (or approved-domain) funding announcement links from a listing page.

    Skips PDFs (handled by `select_relevant_pdf_links`), boilerplate navigation links,
    login links, and off-domain URLs. Never invents URLs or performs network requests.
    """
    if max_links <= 0 or not html_content:
        return []

    base_host = (urlparse(base_url).hostname or "").lower().removeprefix("www.")
    allowed_hosts = {base_host} if base_host else set()
    if approved_domains:
        for d in approved_domains:
            norm = d.strip().lower().removeprefix("www.")
            if norm:
                allowed_hosts.add(norm)

    base_norm = base_url.split("#", 1)[0].rstrip("/").lower()
    soup = BeautifulSoup(html_content, "html.parser")
    for tag in soup(list(_BOILERPLATE_TAGS)):
        tag.decompose()
    root = soup.find("main") or soup.find("article") or soup.body or soup
    for tag in root(["nav", "header", "footer", "aside"]):
        tag.decompose()

    results: list[dict[str, str]] = []
    seen: set[str] = set()
    for a in root.find_all("a", href=True):
        href = str(a["href"]).strip()
        if not href or href.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue
        absolute = urljoin(base_url, href).split("#", 1)[0]
        if absolute.rstrip("/").lower() == base_norm:
            continue
        if ".pdf" in absolute.lower():
            continue
        parsed = urlparse(absolute)
        if parsed.scheme.lower() not in {"http", "https"}:
            continue
        host = (parsed.hostname or "").lower().removeprefix("www.")
        if not host or host not in allowed_hosts:
            continue

        low_url = absolute.lower()
        if any(bad in low_url for bad in _IGNORED_ANNOUNCEMENT_PARTS):
            continue

        label = " ".join(a.get_text(" ", strip=True).split())
        combined = f"{low_url} {label.lower()}"
        if not any(kw in combined for kw in _ANNOUNCEMENT_KEYWORDS):
            continue

        if absolute in seen:
            continue
        seen.add(absolute)
        results.append({"url": absolute, "label": label[:200]})
        if len(results) >= max_links:
            break

    return results
