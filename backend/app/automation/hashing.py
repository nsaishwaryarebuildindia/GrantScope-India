"""Content hashing and duplicate detection against existing opportunity records."""

import hashlib
import re
from difflib import SequenceMatcher
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.opportunity import Opportunity


def normalize_text(value: str | None) -> str:
    if not value:
        return ""
    return re.sub(r"\s+", " ", value.strip().lower())


def compute_content_hash(title: str | None, text: str | None) -> str:
    """Compute deterministic SHA-256 hash of normalized title and body text."""
    payload = f"{normalize_text(title)}|{normalize_text(text)[:8000]}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def title_similarity(a: str | None, b: str | None) -> float:
    na, nb = normalize_text(a), normalize_text(b)
    if not na or not nb:
        return 0.0
    return SequenceMatcher(None, na, nb).ratio()


def find_duplicate_opportunity(
    db: Session,
    *,
    canonical_url: str | None,
    content_hash: str | None,
    title: str | None,
    exclude_id: UUID | None = None,
    similarity_threshold: float = 0.88,
) -> tuple[UUID | None, str | None]:
    """Return (duplicate_opportunity_id, reason) or (None, None)."""
    if canonical_url:
        stmt = select(Opportunity).where(Opportunity.canonical_url == canonical_url)
        if exclude_id:
            stmt = stmt.where(Opportunity.id != exclude_id)
        match = db.scalar(stmt)
        if match is not None:
            return match.id, "canonical_url_match"

    if content_hash:
        stmt = select(Opportunity).where(Opportunity.content_hash == content_hash)
        if exclude_id:
            stmt = stmt.where(Opportunity.id != exclude_id)
        match = db.scalar(stmt)
        if match is not None:
            return match.id, "content_hash_match"

    if title and len(normalize_text(title)) >= 12:
        stmt = select(Opportunity.id, Opportunity.title).limit(500)
        if exclude_id:
            stmt = stmt.where(Opportunity.id != exclude_id)
        for opp_id, existing_title in db.execute(stmt).all():
            if title_similarity(title, existing_title) >= similarity_threshold:
                return opp_id, "title_similarity_match"

    return None, None
