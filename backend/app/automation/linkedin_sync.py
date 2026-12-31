"""Official LinkedIn Company Page sync orchestrator.

Feeds normalized, HTML-escaped LinkedIn post text into the EXISTING
`ingest_document_into_pipeline()` so Gemini classification, P0 freshness,
deduplication, P2 change detection, and mandatory `needs_verification` staging
are reused without duplicating any automation pipeline logic.
"""

import html
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.automation.hashing import compute_content_hash
from app.automation.linkedin_client import LinkedInPost
from app.automation.runner import ingest_document_into_pipeline
from app.core.database import utcnow
from app.models.automation import AutomationLog
from app.models.enums import LogLevel
from app.models.linkedin import LinkedInConnection, LinkedInIngestedPost
from app.models.source import SourceRegistry


def _wrap_post_as_safe_html(post: LinkedInPost, organization_name: str) -> str:
    """Safely HTML-escape LinkedIn post text for the existing HTML extractor."""
    first_line = (post.text.splitlines()[0] if post.text.strip() else "").strip()
    title = first_line[:120] if first_line else f"LinkedIn update from {organization_name}"
    safe_title = html.escape(title)
    safe_org = html.escape(organization_name)
    safe_body = html.escape(post.text).replace("\n", "<br/>\n")
    pub_meta = (
        f'<meta property="article:published_time" content="{post.published_at.isoformat()}" />'
        if post.published_at is not None
        else ""
    )
    return (
        f"<!DOCTYPE html><html><head><title>{safe_title}</title>{pub_meta}</head>"
        f"<body><main><article>"
        f"<header><h1>{safe_title}</h1><p>{safe_org}</p></header>"
        f"<div>{safe_body}</div>"
        f"</article></main></body></html>"
    )


def ingest_linkedin_posts(
    db: Session,
    *,
    connection: LinkedInConnection,
    posts: list[LinkedInPost],
    source: SourceRegistry | None = None,
) -> dict[str, int]:
    """Ingest normalized LinkedIn posts idempotently through the existing pipeline.

    Safety guarantees:
    - Deduplicates strictly by `post_urn` (+ `content_hash`).
    - Escapes all post text before passing to the HTML extractor.
    - Passes `linked_pdf_fetcher=lambda _b, _l: []` so NO outbound PDF/HTTP fetch occurs.
    - Never auto-publishes; genuine candidates stay `needs_verification` / `pending`.
    - Non-funding posts do NOT create Opportunity records.
    """
    counts = {
        "received": len(posts),
        "staged": 0,
        "change_detected": 0,
        "duplicate": 0,
        "non_funding_skipped": 0,
        "failed": 0,
    }

    connection.last_sync_at = utcnow()
    for post in posts:
        if not post.post_urn or not post.text.strip():
            counts["non_funding_skipped"] += 1
            continue

        title_hint = post.text.splitlines()[0][:120]
        content_hash = compute_content_hash(title_hint, post.text)
        existing_post = db.scalar(
            select(LinkedInIngestedPost).where(LinkedInIngestedPost.post_urn == post.post_urn)
        )
        if existing_post is not None and existing_post.content_hash == content_hash:
            counts["duplicate"] += 1
            continue

        canonical_url = post.post_url or f"https://www.linkedin.com/feed/update/{post.post_urn}"
        safe_html = _wrap_post_as_safe_html(post, connection.organization_name)

        result = ingest_document_into_pipeline(
            db,
            source=source,
            url=canonical_url,
            content_type="text/html",
            raw_content=safe_html,
            approved_domains=["linkedin.com", "www.linkedin.com"],
            linked_pdf_fetcher=lambda _base, _links: [],
        )
        status_str = str(result.get("status") or "failed")
        raw_opp_id = result.get("opportunity_id")
        opp_uuid = UUID(str(raw_opp_id)) if raw_opp_id else None

        if existing_post is None:
            existing_post = LinkedInIngestedPost(
                connection_id=connection.id,
                post_urn=post.post_urn,
                post_url=canonical_url,
                published_at_linkedin=post.published_at,
                content_hash=content_hash,
                extraction_status=status_str,
                opportunity_id=opp_uuid,
            )
            db.add(existing_post)
        else:
            existing_post.content_hash = content_hash
            existing_post.extraction_status = status_str
            if opp_uuid is not None:
                existing_post.opportunity_id = opp_uuid

        if status_str == "staged":
            counts["staged"] += 1
        elif status_str == "change_detected":
            counts["change_detected"] += 1
        elif status_str == "duplicate":
            counts["duplicate"] += 1
        elif status_str == "skipped_non_funding":
            counts["non_funding_skipped"] += 1
        else:
            counts["failed"] += 1

    connection.last_successful_sync_at = utcnow()
    connection.last_error = None
    db.add(
        AutomationLog(
            module_name="linkedin_sync",
            level=LogLevel.INFO.value,
            event_type="linkedin_sync_completed",
            message=f"Processed {counts['received']} LinkedIn post(s) for {connection.organization_name}.",
            source_id=source.id if source else None,
            details=counts,
        )
    )
    db.commit()
    return counts
