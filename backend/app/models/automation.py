"""Extraction jobs, verification records, admin users, automation logs, and newsletter models."""

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin, utcnow
from app.models.enums import (
    AdminRole,
    ExtractionJobStatus,
    ExtractionJobType,
    LogLevel,
    VerificationDecision,
    VerifierType,
)

if TYPE_CHECKING:
    from app.models.opportunity import Opportunity
    from app.models.source import SourceCheck, SourceRegistry


class AdminUser(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Protected administrator accounts for verification, publishing, and monitoring."""

    __tablename__ = "admin_users"

    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    hashed_password: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(String(40), default=AdminRole.REVIEWER.value, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_login_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    verifications: Mapped[list["VerificationRecord"]] = relationship(
        back_populates="verified_by_admin"
    )


class ExtractionJob(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Tracks HTML/PDF/RSS/Playwright/AI extraction tasks and retry attempts."""

    __tablename__ = "extraction_jobs"

    source_check_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("source_checks.id", ondelete="SET NULL"), nullable=True
    )
    opportunity_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("opportunities.id", ondelete="SET NULL"), nullable=True
    )
    target_url: Mapped[str] = mapped_column(Text, nullable=False)
    job_type: Mapped[str] = mapped_column(
        String(30), default=ExtractionJobType.HTML.value, nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(30), default=ExtractionJobStatus.QUEUED.value, index=True, nullable=False
    )
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    ai_provider: Mapped[str | None] = mapped_column(String(50), nullable=True)
    ai_model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    ai_confidence: Mapped[Decimal | None] = mapped_column(Numeric(4, 3), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    extracted_data: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    source_check: Mapped["SourceCheck | None"] = relationship(back_populates="extraction_jobs")
    opportunity: Mapped["Opportunity | None"] = relationship(back_populates="extraction_jobs")
    logs: Mapped[list["AutomationLog"]] = relationship(back_populates="job")


class VerificationRecord(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Audit trail of automated and admin verification decisions for opportunities."""

    __tablename__ = "verification_records"

    opportunity_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("opportunities.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    verifier_type: Mapped[str] = mapped_column(
        String(20), default=VerifierType.ADMIN.value, nullable=False
    )
    verified_by_admin_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("admin_users.id", ondelete="SET NULL"), nullable=True
    )
    decision: Mapped[str] = mapped_column(
        String(30), default=VerificationDecision.PENDING.value, nullable=False
    )
    source_authentic: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    deadline_verified: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    url_reachable: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    field_diff: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)

    opportunity: Mapped["Opportunity"] = relationship(back_populates="verification_records")
    verified_by_admin: Mapped["AdminUser | None"] = relationship(back_populates="verifications")


class AutomationLog(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Structured audit and diagnostic logs produced by automation modules."""

    __tablename__ = "automation_logs"

    module_name: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    level: Mapped[str] = mapped_column(String(15), default=LogLevel.INFO.value, nullable=False)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    source_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("source_registry.id", ondelete="SET NULL"), nullable=True
    )
    opportunity_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("opportunities.id", ondelete="SET NULL"), nullable=True
    )
    job_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("extraction_jobs.id", ondelete="SET NULL"), nullable=True
    )
    details: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)

    source: Mapped["SourceRegistry | None"] = relationship(back_populates="logs")
    opportunity: Mapped["Opportunity | None"] = relationship(back_populates="logs")
    job: Mapped["ExtractionJob | None"] = relationship(back_populates="logs")


class NewsletterSubscriber(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Public newsletter subscribers with optional category preferences."""

    __tablename__ = "newsletter_subscribers"

    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    organisation_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    preferred_categories: Mapped[list[str] | None] = mapped_column(JSONType, nullable=True)
    is_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    subscribed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    unsubscribed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
