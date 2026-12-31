"""Phase 4 & Phase 8 ORM models: NGO Portal, saved opps, application tracking, and notifications."""

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin, utcnow

if TYPE_CHECKING:
    from app.models.opportunity import Opportunity


class NGOUser(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Registered NGO portal user account (separate from admin_users)."""

    __tablename__ = "ngo_users"

    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    hashed_password: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_email_verified: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )
    email_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    notify_funding_alerts: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )
    notify_application_updates: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    profile: Mapped["NGOProfile | None"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    saved_opportunities: Mapped[list["SavedOpportunity"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    applications: Mapped[list["OpportunityApplication"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    documents: Mapped[list["NGODocument"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class NGOProfile(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """NGO organisation profile used for personalised funding recommendations."""

    __tablename__ = "ngo_profiles"

    ngo_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("ngo_users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    organisation_name: Mapped[str] = mapped_column(String(255), nullable=False)
    organisation_type: Mapped[str] = mapped_column(String(80), default="ngo", nullable=False)
    registration_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    registration_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    year_established: Mapped[int | None] = mapped_column(Integer, nullable=True)
    state: Mapped[str | None] = mapped_column(String(100), nullable=True)
    districts: Mapped[list[str] | None] = mapped_column(JSONType, nullable=True)
    focus_sectors: Mapped[list[str] | None] = mapped_column(JSONType, nullable=True)
    capabilities_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    annual_budget_band: Mapped[str | None] = mapped_column(String(100), nullable=True)
    website_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    has_12a: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    has_80g: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    has_csr1: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    has_fcra: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    user: Mapped["NGOUser"] = relationship(back_populates="profile")


class SavedOpportunity(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Opportunities bookmarked by an NGO user."""

    __tablename__ = "saved_opportunities"
    __table_args__ = (
        UniqueConstraint("ngo_user_id", "opportunity_id", name="uq_saved_ngo_opportunity"),
    )

    ngo_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("ngo_users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    opportunity_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("opportunities.id", ondelete="CASCADE"), index=True, nullable=False
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    user: Mapped["NGOUser"] = relationship(back_populates="saved_opportunities")
    opportunity: Mapped["Opportunity"] = relationship()


class OpportunityApplication(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """NGO application tracking record for a published opportunity."""

    __tablename__ = "opportunity_applications"
    __table_args__ = (
        UniqueConstraint("ngo_user_id", "opportunity_id", name="uq_application_ngo_opportunity"),
    )

    ngo_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("ngo_users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    opportunity_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("opportunities.id", ondelete="CASCADE"), index=True, nullable=False
    )
    status: Mapped[str] = mapped_column(String(40), default="interested", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["NGOUser"] = relationship(back_populates="applications")
    opportunity: Mapped["Opportunity"] = relationship()


class Notification(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """In-app notification and mock email delivery queue record."""

    __tablename__ = "notifications"

    recipient_type: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    recipient_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    related_opportunity_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("opportunities.id", ondelete="SET NULL"), nullable=True
    )
    channel: Mapped[str] = mapped_column(String(30), default="in_app", nullable=False)
    delivery_status: Mapped[str] = mapped_column(String(30), default="mock_sent", nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    delivered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class NGODocument(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Private NGO registration certificate metadata (12A, 80G, CSR-1, FCRA)."""

    __tablename__ = "ngo_documents"
    __table_args__ = (
        UniqueConstraint("ngo_user_id", "document_type", name="uq_ngo_document_type"),
    )

    ngo_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("ngo_users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    document_type: Mapped[str] = mapped_column(String(20), nullable=False)
    object_key: Mapped[str] = mapped_column(String(500), unique=True, nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    security_scan_status: Mapped[str] = mapped_column(
        String(30), default="unscanned", server_default="unscanned", nullable=False
    )
    verification_status: Mapped[str] = mapped_column(
        String(20), default="pending", server_default="pending", nullable=False
    )
    verified_by_admin_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("admin_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    user: Mapped["NGOUser"] = relationship(back_populates="documents")
