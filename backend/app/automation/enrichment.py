"""Conservative extraction helpers for official application URLs and INR funding amounts.

STRICT RULES:
- Never fabricate or invent URLs.
- Never substitute the source listing/announcement URL as `official_application_url`.
- Preserve login-gated official application/registration URLs when verified from the page.
- Never convert uncertain or vague funding wording into fabricated numbers.
"""

import re
from decimal import Decimal, InvalidOperation
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from app.automation.security import UnsafeURLError, canonicalize_url, validate_safe_url

_APPLY_LABEL_PATTERNS = (
    re.compile(r"\bapply\s*now\b", re.IGNORECASE),
    re.compile(r"\bapply\s+online\b", re.IGNORECASE),
    re.compile(r"\bapplication\s+form\b", re.IGNORECASE),
    re.compile(r"\bsubmit\s+(?:your\s+)?(?:proposal|application)\b", re.IGNORECASE),
    re.compile(r"\bregister\s+to\s+apply\b", re.IGNORECASE),
    re.compile(r"\bapply\s+here\b", re.IGNORECASE),
    re.compile(r"\bapply\b", re.IGNORECASE),
)

_APPLY_HREF_HINTS = (
    "apply",
    "application-form",
    "call-for-applications",
    "call-for-proposal",
    "submit-proposal",
    "grant-application",
    "registration",
)

_EXCLUDED_APPLY_HOSTS = (
    "facebook.com",
    "twitter.com",
    "x.com",
    "linkedin.com",
    "youtube.com",
    "instagram.com",
    "whatsapp.com",
    "t.me",
)

_UNCERTAIN_AMOUNT_HINTS = (
    "need-based",
    "need based",
    "as per budget",
    "commensurate",
    "to be decided",
    "tbd",
    "case-by-case",
    "case by case",
    "depends on proposal",
    "variable",
    "unspecified",
)

_MULTIPLIERS: dict[str, Decimal] = {
    "cr": Decimal("10000000"),
    "crore": Decimal("10000000"),
    "crores": Decimal("10000000"),
    "l": Decimal("100000"),
    "lac": Decimal("100000"),
    "lacs": Decimal("100000"),
    "lakh": Decimal("100000"),
    "lakhs": Decimal("100000"),
    "lk": Decimal("100000"),
    "k": Decimal("1000"),
    "thousand": Decimal("1000"),
}

_CURRENCY_PREFIX = r"(?:rs\.?|inr|₹)"
_NUMBER_TOKEN = r"\d+(?:,\d{2,3})*(?:\.\d+)?"
_UNIT_TOKEN = r"(crores?|cr|lakhs?|lacs?|lk|thousands?|k)?"

_RANGE_RE = re.compile(
    rf"(?:{_CURRENCY_PREFIX}\s*)?({_NUMBER_TOKEN})\s*{_UNIT_TOKEN}\s*"
    rf"(?:to|[-–—])\s*(?:{_CURRENCY_PREFIX}\s*)?({_NUMBER_TOKEN})\s*{_UNIT_TOKEN}",
    re.IGNORECASE,
)

_SINGLE_AMOUNT_RE = re.compile(
    rf"{_CURRENCY_PREFIX}\s*({_NUMBER_TOKEN})\s*{_UNIT_TOKEN}",
    re.IGNORECASE,
)

_MAX_HINTS = ("up to", "upto", "maximum", "max", "not exceeding", "ceiling", "capped at")
_MIN_HINTS = ("minimum", "min", "at least", "from", "starting at", "above")


def _safe_distinct_apply_url(candidate: str | None, source_canonical: str) -> str | None:
    if not candidate or not candidate.strip():
        return None
    raw = candidate.strip()
    if raw.lower().startswith(("javascript:", "mailto:", "tel:", "#")):
        return None
    try:
        canon = validate_safe_url(raw, resolve_dns=False)
    except UnsafeURLError:
        return None
    if canon == source_canonical:
        return None
    host = (urlparse(canon).hostname or "").lower()
    if any(host == bad or host.endswith(f".{bad}") for bad in _EXCLUDED_APPLY_HOSTS):
        return None
    # Preserve trailing slash from the original valid candidate for CMS compatibility.
    parsed = urlparse(raw)
    if parsed.scheme.lower() in {"http", "https"} and parsed.hostname:
        return raw.split("#", 1)[0]
    return canon


def extract_official_application_url(
    *,
    source_url: str,
    html_content: str | None = None,
    gemini_candidate: str | None = None,
) -> str | None:
    """Extract a verified official application/registration URL distinct from source_url.

    Never substitutes source_url and never accepts an ungrounded/hallucinated Gemini URL
    that does not appear in the source HTML.
    """
    try:
        source_canonical = canonicalize_url(source_url)
    except UnsafeURLError:
        return None

    page_urls: list[tuple[str, str]] = []
    known_canonicals: set[str] = set()

    if html_content:
        soup = BeautifulSoup(html_content, "html.parser")
        for tag in soup(["script", "style", "noscript", "nav", "footer"]):
            tag.decompose()
        root = soup.find("main") or soup.find("article") or soup.body or soup
        for a in root.find_all("a", href=True):
            href = str(a["href"]).strip()
            if not href or href.startswith(("#", "javascript:", "mailto:", "tel:")):
                continue
            absolute = urljoin(source_url, href).split("#", 1)[0]
            label = " ".join(a.get_text(" ", strip=True).split())
            safe = _safe_distinct_apply_url(absolute, source_canonical)
            if safe:
                page_urls.append((label, safe))
                try:
                    known_canonicals.add(canonicalize_url(safe))
                except UnsafeURLError:
                    pass

    # 1. Prefer high-confidence anchor labels from the page itself (preserves login-gated forms).
    for pattern in _APPLY_LABEL_PATTERNS:
        for label, url in page_urls:
            if pattern.search(label):
                return url

    # 2. Secondary check: validate Gemini's candidate strictly against URLs actually on the page.
    if gemini_candidate:
        safe_gem = _safe_distinct_apply_url(gemini_candidate, source_canonical)
        if safe_gem:
            try:
                gem_canon = canonicalize_url(safe_gem)
            except UnsafeURLError:
                gem_canon = ""
            if not html_content or gem_canon in known_canonicals or gemini_candidate.strip() in html_content:
                return safe_gem

    # 3. Fallback: explicit application-form URL pattern in page links.
    for _label, url in page_urls:
        low_path = (urlparse(url).path or "").lower()
        if any(hint in low_path for hint in _APPLY_HREF_HINTS):
            if ".pdf" not in low_path:
                return url

    return None


def _to_decimal_inr(num_str: str, unit_str: str | None) -> Decimal | None:
    try:
        base = Decimal(num_str.replace(",", ""))
    except (InvalidOperation, ValueError):
        return None
    if base <= 0:
        return None
    unit = (unit_str or "").strip().lower()
    if unit:
        mult = _MULTIPLIERS.get(unit)
        if mult is None:
            return None
        val = base * mult
    else:
        val = base
    return val.quantize(Decimal("0.01"))


def parse_indian_funding_amount(
    raw_text: str | None,
) -> tuple[Decimal | None, Decimal | None]:
    """Parse conservative (min_inr, max_inr) from descriptive Indian funding text.

    Returns (None, None) when text is empty, non-INR, or too uncertain to quantify safely.
    For annual/per-beneficiary text (e.g. 'approximately Rs 4.8 lakhs per year per fellow'),
    returns the stated unit amount rather than inventing a multiplied total.
    """
    if not raw_text or not raw_text.strip():
        return None, None
    text = raw_text.strip()
    low = text.lower()

    if any(hint in low for hint in _UNCERTAIN_AMOUNT_HINTS):
        return None, None

    # Require INR marker or Indian unit word so unrelated numbers (e.g. "3 years", "50 students") aren't parsed.
    has_inr_signal = bool(
        re.search(rf"{_CURRENCY_PREFIX}|\b(?:crores?|lakhs?|lacs?|rupees?)\b", text, re.IGNORECASE)
    )
    if not has_inr_signal:
        return None, None

    # 1. Explicit range (e.g., "Rs. 5 lakh to Rs. 25 lakh", "₹10–20 lakhs").
    m_range = _RANGE_RE.search(text)
    if m_range:
        n1, u1, n2, u2 = m_range.groups()
        # Inherit right-side unit when omitted on the left (e.g., "5-10 lakhs").
        effective_u1 = u1 or u2
        v1 = _to_decimal_inr(n1, effective_u1)
        v2 = _to_decimal_inr(n2, u2)
        if v1 is not None and v2 is not None:
            if v1 <= v2:
                return v1, v2
            return v2, v1

    # 2. Single explicit INR amount.
    m_single = _SINGLE_AMOUNT_RE.search(text)
    if m_single:
        num, unit = m_single.groups()
        val = _to_decimal_inr(num, unit)
        if val is None:
            return None, None
        prefix = low[: m_single.start()]
        if any(h in prefix[-25:] for h in _MAX_HINTS):
            return None, val
        if any(h in prefix[-25:] for h in _MIN_HINTS):
            return val, None
        return val, val

    return None, None
