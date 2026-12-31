"""Core Opportunity ORM model matching PROJECT_PLAN.md Section 2."""

from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import AdminApprovalStatus, OpportunityStatus, OpportunityType

if TYPE_CHECKING:
    from app.models.automation import AutomationLog, ExtractionJob, VerificationRecord
    from app.models.source import SourceRegistry
    from app.models.taxonomy import Category, Organisation, Sector


class Opportunity(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Centralized funding opportunity record."""

    __tablename__ = "opportunities"
    __table_args__ = (
        Index("ix_opportunities_status_published_at", "status", "published_at"),
        Index(
            "uq_opportunities_canonical_url_not_null",
            "canonical_url",
            unique=True,
            postgresql_where=text("canonical_url IS NOT NULL"),
            sqlite_where=text("canonical_url IS NOT NULL"),
        ),
    )

    slug: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(500), index=True, nullable=False)

    organisation_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organisations.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    organisation_name_raw: Mapped[str | None] = mapped_column(String(255), nullable=True)
    organisation_website: Mapped[str | None] = mapped_column(Text, nullable=True)

    opportunity_type: Mapped[str] = mapped_column(
        String(50), default=OpportunityType.OTHER.value, nullable=False
    )

    category_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("categories.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    sector_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sectors.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )

    short_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    funding_amount_text: Mapped[str | None] = mapped_column(String(255), nullable=True)
    funding_amount_min: Mapped[Decimal | None] = mapped_column(Numeric(15, 2), nullable=True)
    funding_amount_max: Mapped[Decimal | None] = mapped_column(Numeric(15, 2), nullable=True)
    currency: Mapped[str | None] = mapped_column(String(10), default="INR", nullable=True)

    eligible_applicants: Mapped[str | None] = mapped_column(Text, nullable=True)
    geographic_eligibility: Mapped[str | None] = mapped_column(Text, nullable=True)
    state_eligibility: Mapped[list[str] | None] = mapped_column(JSONType, nullable=True)
    district_eligibility: Mapped[list[str] | None] = mapped_column(JSONType, nullable=True)
    registration_requirements: Mapped[str | None] = mapped_column(Text, nullable=True)
    required_documents: Mapped[list[str] | None] = mapped_column(JSONType, nullable=True)

    opening_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    application_deadline: Mapped[date | None] = mapped_column(Date, index=True, nullable=True)
    announcement_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    last_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    official_application_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    original_source_url: Mapped[str] = mapped_column(Text, index=True, nullable=False)
    canonical_url: Mapped[str | None] = mapped_column(Text, nullable=True)

    source_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("source_registry.id", ondelete="SET NULL"), nullable=True
    )

    status: Mapped[str] = mapped_column(
        String(40), default=OpportunityStatus.DISCOVERED.value, index=True, nullable=False
    )
    admin_approval_status: Mapped[str] = mapped_column(
        String(40), default=AdminApprovalStatus.PENDING.value, nullable=False
    )
    ai_extraction_confidence: Mapped[Decimal | None] = mapped_column(
        Numeric(4, 3), nullable=True
    )

    is_featured: Mapped[bool] = mapped_column(
        Boolean, default=False, index=True, nullable=False
    )
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), index=True, nullable=True
    )

    content_hash: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    duplicate_of_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("opportunities.id", ondelete="SET NULL"),
        nullable=True,
    )
    raw_extracted_payload: Mapped[dict[str, Any] | None] = mapped_column(
        JSONType, nullable=True
    )

    organisation: Mapped["Organisation | None"] = relationship(back_populates="opportunities")
    category: Mapped["Category | None"] = relationship(back_populates="opportunities")
    sector: Mapped["Sector | None"] = relationship(back_populates="opportunities")
    source: Mapped["SourceRegistry | None"] = relationship(back_populates="opportunities")
    duplicate_of: Mapped["Opportunity | None"] = relationship(remote_side="Opportunity.id")
    extraction_jobs: Mapped[list["ExtractionJob"]] = relationship(
        back_populates="opportunity"
    )
    verification_records: Mapped[list["VerificationRecord"]] = relationship(
        back_populates="opportunity", cascade="all, delete-orphan"
    )
    logs: Mapped[list["AutomationLog"]] = relationship(back_populates="opportunity")
