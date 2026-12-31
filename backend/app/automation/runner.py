"""Phase 1: Functional local automation runner.

Orchestrates:
  URL SSRF check -> robots.txt policy -> HTTP fetch (or injected test payload)
  -> HTML/RSS/PDF extraction -> content hash & dedup -> Mock/Gemini AI analysis
  -> Opportunity draft creation (NEVER auto-published!) -> SourceCheck & logs.
"""

import re
from urllib.parse import urldefrag, urljoin
from uuid import UUID

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.automation.change_detection import compare_opportunity_fields
from app.automation.discovery import discover_source_announcements
from app.automation.enrichment import (
    extract_official_application_url,
    parse_indian_funding_amount,
)
from app.automation.extractors import (
    extract_html_document,
    extract_pdf_document,
    parse_feed_items,
    select_relevant_pdf_links,
)
from app.automation.freshness import assess_freshness
from app.automation.gemini_adapter import get_ai_provider
from app.automation.hashing import compute_content_hash, find_duplicate_opportunity
from app.automation.retry import execute_with_retry
from app.automation.robots import can_fetch_from_robots_txt, robots_txt_url_for
from app.automation.security import UnsafeURLError, validate_safe_url
from app.core.config import get_settings
from app.core.database import utcnow
from app.models.automation import AutomationLog, ExtractionJob, VerificationRecord
from app.models.enums import (
    AdminApprovalStatus,
    ExtractionJobStatus,
    ExtractionJobType,
    LogLevel,
    MonitoringMethod,
    OpportunityStatus,
    SourceCheckStatus,
    VerificationDecision,
    VerifierType,
)
from app.models.opportunity import Opportunity
from app.models.source import SourceCheck, SourceRegistry
from app.models.taxonomy import Category, Sector


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
    return slug[:220] or "discovered-opportunity"


def _unique_slug(db: Session, base: str) -> str:
    candidate = base
    n = 2
    while db.scalar(select(Opportunity.id).where(Opportunity.slug == candidate)) is not None:
        candidate = f"{base}-{n}"
        n += 1
    return candidate


def _log(
    db: Session,
    *,
    module_name: str,
    event_type: str,
    message: str,
    level: str = LogLevel.INFO.value,
    source_id: UUID | None = None,
    opportunity_id: UUID | None = None,
    job_id: UUID | None = None,
    details: dict | None = None,
) -> None:
    db.add(
        AutomationLog(
            module_name=module_name,
            level=level,
            event_type=event_type,
            message=message,
            source_id=source_id,
            opportunity_id=opportunity_id,
            job_id=job_id,
            details=details,
        )
    )


MAX_LINKED_PDFS = 2
MAX_DISCOVERED_ANNOUNCEMENTS = 3
MAX_PDF_BYTES = 10 * 1024 * 1024
MAX_REDIRECTS = 3
_REDIRECT_STATUS_CODES = {301, 302, 303, 307, 308}
_LISTING_PAGE_TYPES = frozenset(
    {"schemes_listing", "circulars_listing", "tenders_listing", "funding_announcements"}
)


class RobotsBlockedError(RuntimeError):
    """Raised when robots.txt disallows fetching the target or a redirect destination."""


def fetch_url_with_safe_redirects(
    client: httpx.Client,
    url: str,
    *,
    approved_domains: list[str] | None = None,
    respect_robots: bool = True,
    user_agent: str | None = None,
    resolve_dns: bool = True,
    max_redirects: int = MAX_REDIRECTS,
    max_bytes: int | None = None,
) -> tuple[httpx.Response, str]:
    """Fetch a URL while manually following up to max_redirects SSRF-validated redirects.

    Every hop (including the initial URL) is validated with `validate_safe_url()` and
    checked against `robots.txt` when enabled. Preserves trailing slashes on the wire
    so WordPress/CMS 301 canonical redirects resolve without looping.
    """
    settings = get_settings()
    ua = user_agent or settings.worker_user_agent
    robots_cache: dict[str, tuple[int, str]] = {}

    current_url, _ = urldefrag(url.strip())
    for hop in range(max_redirects + 1):
        # Enforce full SSRF, scheme, private-IP, DNS, and domain allowlist rules.
        validate_safe_url(
            current_url,
            approved_domains=approved_domains,
            resolve_dns=resolve_dns,
        )

        if respect_robots and settings.worker_respect_robots_txt:
            r_url = robots_txt_url_for(current_url)
            if r_url not in robots_cache:
                try:
                    rr = client.get(r_url)
                    robots_cache[r_url] = (rr.status_code, rr.text if rr.status_code == 200 else "")
                except httpx.HTTPError:
                    robots_cache[r_url] = (0, "")
            rc, rtxt = robots_cache[r_url]
            if rc == 200 and not can_fetch_from_robots_txt(rtxt, current_url, ua):
                raise RobotsBlockedError(f"Disallowed by robots.txt policy: {current_url}")

        resp = client.get(current_url)
        if resp.status_code not in _REDIRECT_STATUS_CODES:
            if max_bytes is not None and len(resp.content) > max_bytes:
                raise UnsafeURLError(
                    f"Response body exceeded maximum allowed size ({max_bytes} bytes)."
                )
            return resp, current_url

        if hop >= max_redirects:
            raise UnsafeURLError(f"Too many redirects (maximum {max_redirects} allowed).")

        location = (resp.headers.get("location") or "").strip()
        if not location:
            raise UnsafeURLError(
                f"Redirect response (HTTP {resp.status_code}) is missing a Location header."
            )

        next_url, _ = urldefrag(urljoin(current_url, location))
        if not next_url:
            raise UnsafeURLError("Redirect Location header could not be resolved.")
        current_url = next_url

    raise UnsafeURLError(f"Too many redirects (maximum {max_redirects} allowed).")


def _fetch_linked_pdfs(
    base_url: str,
    pdf_links: list[str],
    *,
    respect_robots: bool = True,
    approved_domains: list[str] | None = None,
    pdf_labels: dict[str, str] | None = None,
) -> list[dict[str, object]]:
    """Safely fetch & extract up to MAX_LINKED_PDFS same-domain relevant PDFs."""
    settings = get_settings()
    candidates = select_relevant_pdf_links(
        base_url,
        pdf_links,
        max_pdfs=MAX_LINKED_PDFS,
        pdf_labels=pdf_labels,
    )
    results: list[dict[str, object]] = []
    if not candidates:
        return results

    with httpx.Client(
        timeout=settings.worker_request_timeout_seconds,
        headers={"User-Agent": settings.worker_user_agent},
        follow_redirects=False,
    ) as client:
        for pdf_url in candidates:
            try:
                resp, final_pdf_url = fetch_url_with_safe_redirects(
                    client,
                    pdf_url,
                    approved_domains=approved_domains,
                    respect_robots=respect_robots,
                    user_agent=settings.worker_user_agent,
                    resolve_dns=True,
                    max_bytes=MAX_PDF_BYTES,
                )
                safe_pdf_url = validate_safe_url(
                    final_pdf_url, approved_domains=approved_domains, resolve_dns=False
                )
                if resp.status_code != 200:
                    continue
                if "pdf" not in resp.headers.get("content-type", "").lower() and not safe_pdf_url.lower().endswith(".pdf"):
                    continue
                pdf_doc = extract_pdf_document(safe_pdf_url, resp.content)
                results.append(
                    {
                        "url": safe_pdf_url,
                        "text": pdf_doc.text[:12000],
                        "metadata": pdf_doc.metadata,
                    }
                )
            except Exception:
                continue
    return results


def ingest_document_into_pipeline(
    db: Session,
    *,
    source: SourceRegistry | None,
    url: str,
    content_type: str,
    raw_content: str | bytes,
    source_check_id: UUID | None = None,
    approved_domains: list[str] | None = None,
    linked_pdf_fetcher=None,
) -> dict[str, object]:
    """Process one fetched/local HTML or PDF document through extraction, dedup, AI, and draft staging.

    Never auto-publishes. Always leaves opportunities at `needs_verification` / `pending`.
    """
    canonical = validate_safe_url(url, approved_domains=approved_domains, resolve_dns=False)

    job_type = (
        ExtractionJobType.PDF.value
        if "pdf" in content_type.lower() or canonical.lower().endswith(".pdf")
        else ExtractionJobType.HTML.value
    )
    job = ExtractionJob(
        source_check_id=source_check_id,
        target_url=canonical,
        job_type=job_type,
        status=ExtractionJobStatus.PROCESSING.value,
        attempts=1,
        max_attempts=3,
        started_at=utcnow(),
    )
    db.add(job)
    db.flush()

    try:
        if job_type == ExtractionJobType.PDF.value:
            pdf_bytes = raw_content if isinstance(raw_content, bytes) else raw_content.encode("latin1")
            doc = extract_pdf_document(canonical, pdf_bytes)
        else:
            html_str = raw_content.decode("utf-8", errors="replace") if isinstance(raw_content, bytes) else raw_content
            doc = extract_html_document(canonical, html_str)

        title = (doc.title or "").strip() or f"Announcement from {canonical[:80]}"

        # P0: Inspect up to 2 relevant same-domain linked PDFs for HTML announcements.
        inspected_pdfs: list[dict[str, object]] = []
        pdf_creation_date_raw: str | None = (
            str(doc.metadata.get("creation_date"))
            if job_type == ExtractionJobType.PDF.value and doc.metadata.get("creation_date")
            else None
        )
        pdf_source_url_hint: str | None = canonical if job_type == ExtractionJobType.PDF.value else None
        combined_text = doc.text
        if job_type == ExtractionJobType.HTML.value:
            pdf_links = doc.metadata.get("pdf_links") or []
            pdf_labels = doc.metadata.get("pdf_labels") or {}
            if isinstance(pdf_links, list) and pdf_links:
                fetcher = linked_pdf_fetcher or (
                    lambda base, links: _fetch_linked_pdfs(
                        base,
                        links,
                        respect_robots=source.respects_robots_txt if source else True,
                        approved_domains=approved_domains,
                        pdf_labels=pdf_labels if isinstance(pdf_labels, dict) else None,
                    )
                )
                inspected_pdfs = fetcher(canonical, pdf_links)
                for pdf_item in inspected_pdfs:
                    pdf_text = str(pdf_item.get("text") or "").strip()
                    if pdf_text:
                        combined_text = f"{combined_text}\n\n[LINKED PDF: {pdf_item.get('url')}]\n{pdf_text}"
                    pmeta = pdf_item.get("metadata") or {}
                    if not pdf_creation_date_raw and isinstance(pmeta, dict) and pmeta.get("creation_date"):
                        pdf_creation_date_raw = str(pmeta["creation_date"])
                    if not pdf_source_url_hint and pdf_item.get("url"):
                        pdf_source_url_hint = str(pdf_item["url"])

            quality = str(doc.metadata.get("extraction_quality") or "ok")
            if quality in {"js_shell", "login_required", "empty_content"} and not inspected_pdfs:
                job.status = ExtractionJobStatus.COMPLETED.value
                job.completed_at = utcnow()
                _log(
                    db,
                    module_name="extraction",
                    level=LogLevel.WARNING.value,
                    event_type="unextractable_source_page",
                    message=f"Skipped unextractable HTML page ({quality}): {canonical}",
                    source_id=source.id if source else None,
                    job_id=job.id,
                    details={"quality": quality, "text_length": len(combined_text.strip())},
                )
                db.commit()
                return {
                    "status": "skipped_unextractable",
                    "reason": quality,
                    "job_id": str(job.id),
                }

        content_hash = compute_content_hash(title, combined_text)

        dup_id, dup_reason = find_duplicate_opportunity(
            db, canonical_url=canonical, content_hash=content_hash, title=title
        )
        if dup_id is not None:
            existing = db.scalar(select(Opportunity).where(Opportunity.id == dup_id))
            # P2: If the same canonical URL has a different content hash, inspect for funding changes
            # without mutating or overwriting the existing verified opportunity.
            if (
                dup_reason == "canonical_url_match"
                and existing is not None
                and existing.content_hash
                and existing.content_hash != content_hash
            ):
                ai = get_ai_provider()
                analysis = ai.analyze_opportunity(combined_text, canonical)
                freshness = assess_freshness(
                    announcement_date_raw=analysis.get("announcement_date_raw") or doc.metadata.get("article:published_time"),
                    opening_date_raw=analysis.get("opening_date_raw"),
                    application_deadline_raw=analysis.get("application_deadline_raw"),
                    financial_year_text=analysis.get("financial_year") or combined_text,
                    source_url=pdf_source_url_hint or canonical,
                    pdf_creation_date_raw=pdf_creation_date_raw,
                )
                diff = compare_opportunity_fields(
                    existing=existing,
                    new_analysis=analysis,
                    new_freshness=freshness,
                    new_pdf_links=[str(p.get("url")) for p in inspected_pdfs if p.get("url")],
                    combined_text=combined_text,
                    new_content_hash=content_hash,
                )
                job.ai_provider = str(analysis.get("provider", ai.provider_name))
                job.ai_model = str(analysis.get("model", ""))
                job.ai_confidence = analysis.get("confidence")
                job.opportunity_id = dup_id
                job.completed_at = utcnow()

                if diff["has_funding_changes"]:
                    job.status = ExtractionJobStatus.COMPLETED.value
                    job.extracted_data = {
                        "change_detected": True,
                        "new_content_hash": content_hash,
                        "diff": diff,
                    }
                    # Record change for admin re-verification without modifying existing record.
                    db.add(
                        VerificationRecord(
                            opportunity_id=existing.id,
                            verifier_type=VerifierType.AUTOMATED.value,
                            decision=VerificationDecision.NEEDS_CHANGES.value,
                            notes=f"Announcement change detected: {diff['summary']}",
                            field_diff=diff,
                        )
                    )
                    if source is not None:
                        cfg = dict(source.monitoring_config or {})
                        cfg["last_content_change_at"] = diff["detected_at"]
                        source.monitoring_config = cfg
                    _log(
                        db,
                        module_name="change_detection",
                        event_type="content_change_detected",
                        message=f"Content change detected for '{existing.title}': {diff['summary']}",
                        source_id=source.id if source else None,
                        opportunity_id=existing.id,
                        job_id=job.id,
                        details={
                            "changed_fields": diff["changed_fields"],
                            "corrigendum_detected": diff["corrigendum_detected"],
                            "deadline_change_type": diff["deadline_change_type"],
                        },
                    )
                    db.commit()
                    return {
                        "status": "change_detected",
                        "opportunity_id": str(existing.id),
                        "job_id": str(job.id),
                        "diff": diff,
                    }

                # Trivial/non-funding page modification: do not flag or overwrite.
                job.status = ExtractionJobStatus.DUPLICATE.value
                job.extracted_data = {
                    "duplicate_reason": "non_funding_content_change",
                    "content_hash": content_hash,
                }
                _log(
                    db,
                    module_name="change_detection",
                    event_type="non_funding_change_ignored",
                    message=f"Ignored non-funding content change at {canonical}",
                    source_id=source.id if source else None,
                    opportunity_id=existing.id,
                    job_id=job.id,
                )
                db.commit()
                return {
                    "status": "duplicate",
                    "opportunity_id": str(existing.id),
                    "reason": "non_funding_content_change",
                    "job_id": str(job.id),
                }

            job.status = ExtractionJobStatus.DUPLICATE.value
            job.completed_at = utcnow()
            job.opportunity_id = dup_id
            job.extracted_data = {"duplicate_reason": dup_reason, "content_hash": content_hash}
            _log(
                db,
                module_name="deduplication",
                event_type="duplicate_skipped",
                message=f"Skipped duplicate URL ({dup_reason}): {canonical}",
                source_id=source.id if source else None,
                opportunity_id=dup_id,
                job_id=job.id,
            )
            db.commit()
            return {"status": "duplicate", "opportunity_id": str(dup_id), "reason": dup_reason, "job_id": str(job.id)}

        ai = get_ai_provider()
        analysis = ai.analyze_opportunity(combined_text, canonical)
        freshness = assess_freshness(
            announcement_date_raw=analysis.get("announcement_date_raw") or doc.metadata.get("article:published_time"),
            opening_date_raw=analysis.get("opening_date_raw"),
            application_deadline_raw=analysis.get("application_deadline_raw"),
            financial_year_text=analysis.get("financial_year") or combined_text,
            source_url=pdf_source_url_hint or canonical,
            pdf_creation_date_raw=pdf_creation_date_raw,
        )
        job.ai_provider = str(analysis.get("provider", ai.provider_name))
        job.ai_model = str(analysis.get("model", ""))
        job.ai_confidence = analysis.get("confidence")
        job.extracted_data = {
            "title": title,
            "content_hash": content_hash,
            "document_metadata": doc.metadata,
            "inspected_pdfs": [p.get("url") for p in inspected_pdfs],
            "freshness": {
                "status": freshness.status,
                "announcement_date": freshness.announcement_date.isoformat() if freshness.announcement_date else None,
                "opening_date": freshness.opening_date.isoformat() if freshness.opening_date else None,
                "application_deadline": freshness.application_deadline.isoformat() if freshness.application_deadline else None,
                "financial_year": freshness.financial_year,
                "reasons": freshness.reasons,
            },
            "analysis": analysis,
        }

        if not analysis.get("is_funding_opportunity"):
            job.status = ExtractionJobStatus.COMPLETED.value
            job.completed_at = utcnow()
            _log(
                db,
                module_name="ai_analysis",
                event_type="non_funding_skipped",
                message=f"Content did not match funding opportunity criteria: {canonical}",
                source_id=source.id if source else None,
                job_id=job.id,
            )
            db.commit()
            return {"status": "skipped_non_funding", "job_id": str(job.id), "analysis": analysis}

        # Map category and sector slugs to real DB IDs when present.
        category_id = None
        if analysis.get("category_slug"):
            cat = db.scalar(select(Category).where(Category.slug == analysis["category_slug"]))
            category_id = cat.id if cat else None

        sector_id = None
        if analysis.get("sector_slug"):
            sec = db.scalar(select(Sector).where(Sector.slug == analysis["sector_slug"]))
            sector_id = sec.id if sec else None

        funding_amount_text = analysis.get("funding_amount_text")
        funding_min, funding_max = parse_indian_funding_amount(funding_amount_text)
        html_source_for_links = (
            (raw_content.decode("utf-8", errors="replace") if isinstance(raw_content, bytes) else raw_content)
            if job_type == ExtractionJobType.HTML.value
            else None
        )
        official_app_url = extract_official_application_url(
            source_url=canonical,
            html_content=html_source_for_links,
            gemini_candidate=analysis.get("official_application_url"),
        )

        opp = Opportunity(
            slug=_unique_slug(db, _slugify(title)),
            title=title[:500],
            source_id=source.id if source else None,
            opportunity_type=str(analysis.get("opportunity_type") or "other"),
            category_id=category_id,
            sector_id=sector_id,
            short_description=analysis.get("short_description"),
            description=combined_text[:8000] if combined_text else None,
            funding_amount_text=funding_amount_text,
            funding_amount_min=funding_min,
            funding_amount_max=funding_max,
            eligible_applicants=analysis.get("eligible_applicants"),
            geographic_eligibility=analysis.get("geographic_eligibility"),
            registration_requirements=analysis.get("registration_requirements"),
            announcement_date=freshness.announcement_date,
            opening_date=freshness.opening_date,
            application_deadline=freshness.application_deadline,
            official_application_url=official_app_url,
            original_source_url=canonical,
            canonical_url=canonical,
            content_hash=content_hash,
            # Safety: NEVER auto-publish and NEVER auto-reject historical-looking records.
            status=OpportunityStatus.NEEDS_VERIFICATION.value,
            admin_approval_status=AdminApprovalStatus.PENDING.value,
            ai_extraction_confidence=analysis.get("confidence"),
            raw_extracted_payload={
                **analysis,
                "financial_year": freshness.financial_year or analysis.get("financial_year"),
                "freshness_status": freshness.status,
                "freshness_reasons": freshness.reasons,
                "inspected_pdfs": [p.get("url") for p in inspected_pdfs],
            },
        )
        db.add(opp)
        db.flush()

        db.add(
            VerificationRecord(
                opportunity_id=opp.id,
                verifier_type=VerifierType.AUTOMATED.value,
                decision=VerificationDecision.PENDING.value,
                notes="; ".join(
                    list(analysis.get("verification_flags", []))
                    + [f"Freshness={freshness.status}"]
                    + freshness.reasons
                ),
            )
        )

        job.opportunity_id = opp.id
        job.status = ExtractionJobStatus.COMPLETED.value
        job.completed_at = utcnow()
        _log(
            db,
            module_name="extraction",
            event_type="opportunity_staged",
            message=f"Staged opportunity '{opp.title}' for admin verification.",
            source_id=source.id if source else None,
            opportunity_id=opp.id,
            job_id=job.id,
        )
        db.commit()
        return {
            "status": "staged",
            "opportunity_id": str(opp.id),
            "job_id": str(job.id),
            "confidence": analysis.get("confidence"),
            "needs_verification_fields": analysis.get("needs_verification_fields", []),
        }
    except Exception as exc:
        job.status = ExtractionJobStatus.FAILED.value
        job.error_message = f"{type(exc).__name__}: {exc}"
        job.completed_at = utcnow()
        _log(
            db,
            module_name="extraction",
            level=LogLevel.ERROR.value,
            event_type="extraction_failed",
            message=f"Extraction failed for {canonical}: {type(exc).__name__}",
            source_id=source.id if source else None,
            job_id=job.id,
            details={"error": str(exc)},
        )
        db.commit()
        return {"status": "failed", "job_id": str(job.id), "error": str(exc)}


def run_source_check(db: Session, source: SourceRegistry) -> SourceCheck:
    """Execute a live, SSRF-safe, robots-aware monitoring check on a registered source."""
    settings = get_settings()
    check = SourceCheck(
        source_id=source.id,
        started_at=utcnow(),
        status=SourceCheckStatus.SKIPPED.value,
        items_discovered=0,
        items_new=0,
    )
    db.add(check)
    db.flush()

    if not source.is_active:
        check.completed_at = utcnow()
        check.error_message = "Source is paused."
        source.last_checked_at = utcnow()
        db.commit()
        return check

    try:
        raw_allow = source.monitoring_config.get("approved_domains")
        approved_domains = raw_allow if isinstance(raw_allow, list) else None

        with httpx.Client(
            timeout=settings.worker_request_timeout_seconds,
            headers={"User-Agent": settings.worker_user_agent},
            follow_redirects=False,
        ) as client:
            def _fetch_once() -> tuple[httpx.Response, str]:
                r, target = fetch_url_with_safe_redirects(
                    client,
                    source.source_url,
                    approved_domains=approved_domains,
                    respect_robots=source.respects_robots_txt,
                    user_agent=settings.worker_user_agent,
                    resolve_dns=True,
                    max_bytes=MAX_PDF_BYTES,
                )
                check.http_status = r.status_code
                r.raise_for_status()
                return r, target

            (resp, final_url), attempts_used, retry_errors = execute_with_retry(
                _fetch_once,
                max_attempts=3,
                base_seconds=0.5,
                max_seconds=10.0,
            )
            check.check_metadata = {
                "attempts": attempts_used,
                "retry_errors": retry_errors,
            }
            safe_url = validate_safe_url(
                final_url,
                approved_domains=approved_domains,
                resolve_dns=False,
            )
            ctype = resp.headers.get("content-type", "text/html")

            items_new = 0
            items_discovered = 1

            if source.monitoring_method == MonitoringMethod.RSS.value or "xml" in ctype.lower():
                feed_items = parse_feed_items(str(source.id), safe_url, resp.text)
                items_discovered = len(feed_items)
                failed_items = 0
                for fi in feed_items[:10]:
                    res = ingest_document_into_pipeline(
                        db,
                        source=source,
                        url=fi.url,
                        content_type="text/html",
                        raw_content=f"<html><head><title>{fi.title or ''}</title></head><body>{fi.summary or ''}</body></html>",
                        source_check_id=check.id,
                        approved_domains=approved_domains,
                    )
                    if res.get("status") == "staged":
                        items_new += 1
                    elif res.get("status") == "failed":
                        failed_items += 1
                if items_discovered > 0 and failed_items == min(items_discovered, 10):
                    check.status = SourceCheckStatus.FAILED.value
                    check.error_message = "All discovered feed items failed extraction."
                    check.items_discovered = items_discovered
                    check.items_new = items_new
                    check.completed_at = utcnow()
                    source.last_checked_at = utcnow()
                    source.consecutive_failures += 1
                    db.commit()
                    return check
            else:
                cfg = source.monitoring_config if isinstance(source.monitoring_config, dict) else {}
                page_type = str(cfg.get("page_type") or "").strip().lower()
                is_listing = (
                    "pdf" not in ctype.lower()
                    and page_type in _LISTING_PAGE_TYPES
                    and cfg.get("is_opportunity_feed") is not False
                )

                if is_listing:
                    discovery = discover_source_announcements(
                        source,
                        resp.text,
                        max_announcements=MAX_DISCOVERED_ANNOUNCEMENTS,
                        max_pdfs=MAX_LINKED_PDFS,
                    )
                    d_status = str(discovery["status"])
                    check.check_metadata = {
                        **(check.check_metadata or {}),
                        "discovery_status": d_status,
                        "discovered_announcements": len(discovery["announcements"]),
                    }

                    if d_status == "unchanged":
                        check.status = SourceCheckStatus.SUCCESS.value
                        check.items_discovered = 0
                        check.items_new = 0
                        check.completed_at = utcnow()
                        source.last_checked_at = utcnow()
                        source.last_successful_check_at = utcnow()
                        source.consecutive_failures = 0
                        db.commit()
                        return check

                    if d_status == "unextractable":
                        check.status = SourceCheckStatus.SUCCESS.value
                        check.items_discovered = 0
                        check.items_new = 0
                        check.error_message = f"Skipped unextractable listing ({discovery['quality']})."
                        check.completed_at = utcnow()
                        source.last_checked_at = utcnow()
                        _log(
                            db,
                            module_name="discovery",
                            level=LogLevel.WARNING.value,
                            event_type="unextractable_listing_skipped",
                            message=f"Listing page {safe_url} skipped ({discovery['quality']}).",
                            source_id=source.id,
                            details={"quality": discovery["quality"]},
                        )
                        db.commit()
                        return check

                    # Process discovered child announcement pages safely (SSRF, domain, robots, retry).
                    ann_list = discovery["announcements"]
                    items_discovered = 1 + len(ann_list)
                    failed_count = 0
                    skipped_count = 0
                    failed_urls: list[str] = []
                    for ann in ann_list:
                        ann_url = str(ann.get("url") or "").strip()
                        if not ann_url:
                            continue
                        try:
                            (ann_resp, ann_final_url), _att, _errs = execute_with_retry(
                                lambda target=ann_url: fetch_url_with_safe_redirects(
                                    client,
                                    target,
                                    approved_domains=approved_domains,
                                    respect_robots=source.respects_robots_txt,
                                    user_agent=settings.worker_user_agent,
                                    resolve_dns=True,
                                    max_bytes=MAX_PDF_BYTES,
                                ),
                                max_attempts=2,
                                base_seconds=0.3,
                                max_seconds=5.0,
                            )
                            ann_resp.raise_for_status()
                            ann_safe_url = validate_safe_url(
                                ann_final_url,
                                approved_domains=approved_domains,
                                resolve_dns=False,
                            )
                            ann_ctype = ann_resp.headers.get("content-type", "text/html")
                            ann_res = ingest_document_into_pipeline(
                                db,
                                source=source,
                                url=ann_safe_url,
                                content_type=ann_ctype,
                                raw_content=(
                                    ann_resp.content
                                    if "pdf" in ann_ctype.lower()
                                    else ann_resp.text
                                ),
                                source_check_id=check.id,
                                approved_domains=approved_domains,
                            )
                            ann_status = ann_res.get("status")
                            if ann_status == "staged":
                                items_new += 1
                            elif ann_status == "failed":
                                failed_count += 1
                                failed_urls.append(ann_url)
                            else:
                                skipped_count += 1
                        except (RobotsBlockedError, UnsafeURLError) as policy_exc:
                            # Permanent policy blocks are skipped honestly without forcing endless retries.
                            skipped_count += 1
                            _log(
                                db,
                                module_name="discovery",
                                level=LogLevel.WARNING.value,
                                event_type="announcement_blocked_by_policy",
                                message=f"Blocked unsafe/disallowed announcement {ann_url}: {type(policy_exc).__name__}",
                                source_id=source.id,
                                details={"url": ann_url, "error": str(policy_exc)[:300]},
                            )
                        except Exception as ann_exc:
                            failed_count += 1
                            failed_urls.append(ann_url)
                            _log(
                                db,
                                module_name="discovery",
                                level=LogLevel.WARNING.value,
                                event_type="announcement_fetch_failed",
                                message=f"Failed announcement {ann_url}: {type(ann_exc).__name__}",
                                source_id=source.id,
                                details={"url": ann_url, "error": str(ann_exc)[:300]},
                            )

                    # Also inspect the listing page itself (preserves Coffee Board tender table text & PDFs).
                    res = ingest_document_into_pipeline(
                        db,
                        source=source,
                        url=safe_url,
                        content_type=ctype,
                        raw_content=resp.text,
                        source_check_id=check.id,
                        approved_domains=approved_domains,
                    )
                    listing_status = res.get("status")
                    if listing_status == "staged":
                        items_new += 1
                    elif listing_status == "failed":
                        failed_count += 1
                        failed_urls.append(safe_url)
                    else:
                        skipped_count += 1

                    check.check_metadata = {
                        **(check.check_metadata or {}),
                        "discovery_status": d_status,
                        "discovered_announcements": len(ann_list),
                        "staged_count": items_new,
                        "skipped_count": skipped_count,
                        "failed_count": failed_count,
                        "failed_urls": failed_urls[:10],
                    }

                    if failed_count > 0:
                        # Do NOT persist last_page_hash and do NOT mark SUCCESS on partial/full failure.
                        check.status = SourceCheckStatus.FAILED.value
                        check.items_discovered = items_discovered
                        check.items_new = items_new
                        check.error_message = (
                            f"{failed_count} item(s) failed during discovery; "
                            f"{items_new} staged, {skipped_count} skipped. "
                            "Page hash not saved so failed items retry."
                        )
                        check.completed_at = utcnow()
                        source.last_checked_at = utcnow()
                        source.consecutive_failures += 1
                        db.commit()
                        return check

                    # Persist listing hash only when ALL discovered items succeeded or were cleanly skipped.
                    if discovery.get("content_hash"):
                        source.monitoring_config = {
                            **cfg,
                            "last_page_hash": discovery["content_hash"],
                        }
                else:
                    res = ingest_document_into_pipeline(
                        db,
                        source=source,
                        url=safe_url,
                        content_type=ctype,
                        raw_content=resp.content if "pdf" in ctype.lower() else resp.text,
                        source_check_id=check.id,
                        approved_domains=approved_domains,
                    )
                    if res.get("status") == "staged":
                        items_new = 1
                    elif res.get("status") == "failed":
                        check.status = SourceCheckStatus.FAILED.value
                        check.error_message = str(res.get("error") or "Document ingestion failed.")
                        check.items_discovered = items_discovered
                        check.items_new = 0
                        check.completed_at = utcnow()
                        source.last_checked_at = utcnow()
                        source.consecutive_failures += 1
                        db.commit()
                        return check

            check.status = SourceCheckStatus.SUCCESS.value
            check.items_discovered = items_discovered
            check.items_new = items_new
            check.completed_at = utcnow()
            source.last_checked_at = utcnow()
            source.last_successful_check_at = utcnow()
            source.consecutive_failures = 0
            db.commit()
            return check

    except RobotsBlockedError as exc:
        check.status = SourceCheckStatus.BLOCKED_BY_ROBOTS.value
        check.completed_at = utcnow()
        check.error_message = "Disallowed by robots.txt policy."
        source.last_checked_at = utcnow()
        _log(
            db,
            module_name="monitoring",
            level=LogLevel.WARNING.value,
            event_type="blocked_by_robots",
            message=str(exc),
            source_id=source.id,
        )
        db.commit()
        return check
    except UnsafeURLError as exc:
        check.status = SourceCheckStatus.FAILED.value
        check.error_message = f"Security policy blocked URL: {exc}"
        check.completed_at = utcnow()
        source.last_checked_at = utcnow()
        source.consecutive_failures += 1
        _log(
            db,
            module_name="monitoring",
            level=LogLevel.WARNING.value,
            event_type="ssrf_blocked",
            message=str(exc),
            source_id=source.id,
        )
        db.commit()
        return check
    except Exception as exc:
        check.status = SourceCheckStatus.FAILED.value
        check.error_message = f"{type(exc).__name__}: {exc}"
        check.completed_at = utcnow()
        source.last_checked_at = utcnow()
        source.consecutive_failures += 1
        _log(
            db,
            module_name="monitoring",
            level=LogLevel.ERROR.value,
            event_type="source_check_failed",
            message=f"Source check failed for {source.source_name}: {type(exc).__name__}",
            source_id=source.id,
        )
        db.commit()
        return check
