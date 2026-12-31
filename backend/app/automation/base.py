"""Shared dataclasses and protocol interfaces for automation modules A–J."""

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any


@dataclass(slots=True)
class DiscoveredItem:
    """Candidate announcement returned by a discovery/monitoring module."""

    source_id: str
    url: str
    title: str | None = None
    summary: str | None = None
    published_at: datetime | None = None
    raw_metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ExtractedDocument:
    """Raw structured text extracted from an HTML page, feed entry, or PDF."""

    url: str
    content_type: str
    text: str
    title: str | None = None
    links: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class AIAnalysisResult:
    """Structured result produced by an AI provider analysis."""

    is_funding_opportunity: bool
    confidence: float
    provider: str
    model: str
    extracted_fields: dict[str, Any] = field(default_factory=dict)
    reasoning: str | None = None


@dataclass(slots=True)
class VerificationResult:
    """Result from automated verification checks prior to admin review."""

    source_authentic: bool | None
    url_reachable: bool | None
    deadline_verified: bool | None
    notes: str | None = None


@dataclass(slots=True)
class DeadlineAssessment:
    """Status assessment produced by the deadline tracking module."""

    application_deadline: date | None
    is_expired: bool
    days_remaining: int | None
    is_closing_soon: bool
