"""P0 Freshness & Validity Engine for GrantScope India.

Uses timezone-aware current date handling in Asia/Kolkata.
Never invents dates. An old PDF upload/creation date without a confirmed
past deadline produces `possibly_historical`, NEVER `expired`.
"""

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from zoneinfo import ZoneInfo

INDIA_TZ = ZoneInfo("Asia/Kolkata")

_MONTHS: dict[str, int] = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}

_ISO_DATE_RE = re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b")
_DMY_NUM_RE = re.compile(r"\b(\d{1,2})[./-](\d{1,2})[./-](\d{2,4})\b")
_DMY_TEXT_RE = re.compile(
    r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?([A-Za-z]{3,9})[,\s]+(\d{4})\b",
    re.IGNORECASE,
)
_MDY_TEXT_RE = re.compile(
    r"\b([A-Za-z]{3,9})\s+(\d{1,2})(?:st|nd|rd|th)?[,\s]+(\d{4})\b",
    re.IGNORECASE,
)
_FY_RE = re.compile(
    r"\b(?:FY|F\.Y\.|Financial\s+Year)\s*(\d{4})\s*[-–/]\s*(\d{2}|\d{4})\b",
    re.IGNORECASE,
)
_CYCLE_YEAR_RE = re.compile(
    r"\b(?:applications?|fellowship|call|grants?|scheme|proposals?|cycle|program(?:me)?|cohort|round)\b"
    r"[^\n.;]{0,35}?\b(20\d{2})\s*[-–/]\s*(\d{2}|20\d{2})\b",
    re.IGNORECASE,
)
_URL_YEAR_RE = re.compile(r"/(20\d{2})(?:/\d{2})?/")


@dataclass(slots=True)
class FreshnessAssessment:
    """Structured freshness classification returned by assess_freshness()."""

    status: str  # "active" | "upcoming" | "expired" | "possibly_historical" | "unknown"
    announcement_date: date | None = None
    opening_date: date | None = None
    application_deadline: date | None = None
    financial_year: str | None = None
    url_year_hint: int | None = None
    reasons: list[str] = field(default_factory=list)


def india_today() -> date:
    """Return today's date in Asia/Kolkata timezone."""
    return datetime.now(INDIA_TZ).date()


def _safe_date(year: int, month: int, day: int) -> date | None:
    if not (1990 <= year <= 2100):
        return None
    try:
        return date(year, month, day)
    except ValueError:
        return None


def parse_indian_date(raw: str | None) -> date | None:
    """Parse common Indian & ISO date strings into a date object, or None if invalid/missing."""
    if not raw or not raw.strip():
        return None
    text = raw.strip()

    m = _ISO_DATE_RE.search(text)
    if m:
        return _safe_date(int(m.group(1)), int(m.group(2)), int(m.group(3)))

    m = _DMY_TEXT_RE.search(text)
    if m:
        month = _MONTHS.get(m.group(2).lower())
        if month:
            return _safe_date(int(m.group(3)), month, int(m.group(1)))

    m = _MDY_TEXT_RE.search(text)
    if m:
        month = _MONTHS.get(m.group(1).lower())
        if month:
            return _safe_date(int(m.group(3)), month, int(m.group(2)))

    m = _DMY_NUM_RE.search(text)
    if m:
        day, month, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if year < 100:
            year += 2000 if year <= 79 else 1900
        return _safe_date(year, month, day)

    return None


def parse_financial_year(text: str | None) -> tuple[int, int] | None:
    """Extract Indian financial year (April 1 start_year -> March 31 end_year)."""
    if not text:
        return None
    m = _FY_RE.search(text) or _CYCLE_YEAR_RE.search(text)
    if not m:
        return None
    start = int(m.group(1))
    end_raw = m.group(2)
    end = int(end_raw) if len(end_raw) == 4 else (start // 100) * 100 + int(end_raw)
    if end != start + 1:
        return None
    return start, end


def extract_url_year(url: str | None) -> int | None:
    """Extract an upload path year hint (e.g. /uploads/2017/08/) if present."""
    if not url:
        return None
    m = _URL_YEAR_RE.search(url)
    if not m:
        return None
    year = int(m.group(1))
    return year if 1990 <= year <= 2100 else None


def assess_freshness(
    *,
    announcement_date_raw: str | None = None,
    opening_date_raw: str | None = None,
    application_deadline_raw: str | None = None,
    financial_year_text: str | None = None,
    source_url: str | None = None,
    pdf_creation_date_raw: str | None = None,
    reference_date: date | None = None,
) -> FreshnessAssessment:
    """Evaluate announcement freshness without inventing dates or assuming upload date proves expiry."""
    today = reference_date or india_today()
    announcement_date = parse_indian_date(announcement_date_raw)
    opening_date = parse_indian_date(opening_date_raw)
    application_deadline = parse_indian_date(application_deadline_raw)
    fy_tuple = parse_financial_year(financial_year_text)
    fy_label = f"FY {fy_tuple[0]}-{str(fy_tuple[1])[-2:]}" if fy_tuple else None
    url_year = extract_url_year(source_url)
    pdf_created = parse_indian_date(pdf_creation_date_raw)

    reasons: list[str] = []

    # 1. Explicit application deadline is strongest evidence.
    if application_deadline is not None:
        if application_deadline < today:
            reasons.append(f"Application deadline {application_deadline.isoformat()} is before {today.isoformat()}.")
            return FreshnessAssessment(
                status="expired",
                announcement_date=announcement_date,
                opening_date=opening_date,
                application_deadline=application_deadline,
                financial_year=fy_label,
                url_year_hint=url_year,
                reasons=reasons,
            )
        if opening_date is not None and opening_date > today:
            reasons.append(f"Opening date {opening_date.isoformat()} is in the future.")
            return FreshnessAssessment(
                status="upcoming",
                announcement_date=announcement_date,
                opening_date=opening_date,
                application_deadline=application_deadline,
                financial_year=fy_label,
                url_year_hint=url_year,
                reasons=reasons,
            )
        reasons.append(f"Application deadline {application_deadline.isoformat()} is on or after {today.isoformat()}.")
        return FreshnessAssessment(
            status="active",
            announcement_date=announcement_date,
            opening_date=opening_date,
            application_deadline=application_deadline,
            financial_year=fy_label,
            url_year_hint=url_year,
            reasons=reasons,
        )

    # 2. Future opening date with no deadline yet.
    if opening_date is not None and opening_date > today:
        reasons.append(f"Opening date {opening_date.isoformat()} is in the future (deadline not specified).")
        return FreshnessAssessment(
            status="upcoming",
            announcement_date=announcement_date,
            opening_date=opening_date,
            application_deadline=None,
            financial_year=fy_label,
            url_year_hint=url_year,
            reasons=reasons,
        )

    # 3. Financial-year reference with no explicit deadline.
    if fy_tuple is not None:
        fy_start, fy_end = fy_tuple
        fy_start_date = date(fy_start, 4, 1)
        fy_end_date = date(fy_end, 3, 31)
        if fy_end_date < today:
            reasons.append(f"References past financial year {fy_label} (ended {fy_end_date.isoformat()}); no explicit deadline confirmed.")
            return FreshnessAssessment(
                status="possibly_historical",
                announcement_date=announcement_date,
                opening_date=opening_date,
                application_deadline=None,
                financial_year=fy_label,
                url_year_hint=url_year,
                reasons=reasons,
            )
        if fy_start_date > today:
            reasons.append(f"References upcoming financial year {fy_label} (starts {fy_start_date.isoformat()}).")
            return FreshnessAssessment(
                status="upcoming",
                announcement_date=announcement_date,
                opening_date=opening_date,
                application_deadline=None,
                financial_year=fy_label,
                url_year_hint=url_year,
                reasons=reasons,
            )
        reasons.append(f"References current financial year {fy_label}; verify exact deadline.")
        return FreshnessAssessment(
            status="active",
            announcement_date=announcement_date,
            opening_date=opening_date,
            application_deadline=None,
            financial_year=fy_label,
            url_year_hint=url_year,
            reasons=reasons,
        )

    # 4. Old PDF upload URL or old PDF creation date WITHOUT confirmed expiry => possibly_historical (NOT expired!).
    if url_year is not None and url_year <= today.year - 2:
        reasons.append(f"Source URL contains historical year path ({url_year}); no confirmed deadline.")
        return FreshnessAssessment(
            status="possibly_historical",
            announcement_date=announcement_date,
            opening_date=opening_date,
            application_deadline=None,
            financial_year=None,
            url_year_hint=url_year,
            reasons=reasons,
        )
    if pdf_created is not None and pdf_created.year <= today.year - 2:
        reasons.append(f"PDF creation date ({pdf_created.isoformat()}) is older than 2 years; no confirmed deadline.")
        return FreshnessAssessment(
            status="possibly_historical",
            announcement_date=announcement_date,
            opening_date=opening_date,
            application_deadline=None,
            financial_year=None,
            url_year_hint=url_year,
            reasons=reasons,
        )

    reasons.append("No publication date, opening date, deadline, or financial year confirmed.")
    return FreshnessAssessment(
        status="unknown",
        announcement_date=announcement_date,
        opening_date=opening_date,
        application_deadline=None,
        financial_year=None,
        url_year_hint=url_year,
        reasons=reasons,
    )
