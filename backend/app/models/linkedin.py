"""ORM models for official LinkedIn Company Page connection and post ingestion."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin, UUIDPrimaryKeyMixin


class LinkedInConnection(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Stores an authorized LinkedIn Company Page connection with encrypted tokens."""

    __tablename__ = "linkedin_connections"

    organization_urn: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    organization_name: Mapped[str] = mapped_column(String(255), nullable=False)
    connected_by_admin_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("admin_users.id", ondelete="SET NULL"),
        nullable=True,
    )
    access_token_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    refresh_token_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    token_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    refresh_token_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    scopes: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(
        String(30), default="disconnected", index=True, nullable=False
    )
    last_sync_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_successful_sync_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)

    posts: Mapped[list["LinkedInIngestedPost"]] = relationship(
        back_populates="connection", cascade="all, delete-orphan"
    )


class LinkedInIngestedPost(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Tracks ingested Company Page posts for strict idempotency and duplicate detection."""

    __tablename__ = "linkedin_ingested_posts"

    connection_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("linkedin_connections.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    post_urn: Mapped[str] = mapped_column(String(200), unique=True, index=True, nullable=False)
    post_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    published_at_linkedin: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    content_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    extraction_status: Mapped[str] = mapped_column(
        String(30), default="queued", index=True, nullable=False
    )
    opportunity_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("opportunities.id", ondelete="SET NULL"),
        nullable=True,
    )

    connection: Mapped["LinkedInConnection"] = relationship(back_populates="posts")
