"""Source registry and source check monitoring ORM models."""

from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import MonitoringMethod, SourceCheckStatus, SourceType

if TYPE_CHECKING:
    from app.models.automation import AutomationLog, ExtractionJob
    from app.models.opportunity import Opportunity
    from app.models.taxonomy import Organisation


class SourceRegistry(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Registered websites, feeds, and authorized APIs monitored for opportunities."""

    __tablename__ = "source_registry"

    source_name: Mapped[str] = mapped_column(String(255), nullable=False)
    source_url: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    organisation_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("organisations.id", ondelete="SET NULL"), nullable=True
    )
    source_type: Mapped[str] = mapped_column(
        String(50), default=SourceType.GOVT_WEBSITE.value, nullable=False
    )
    monitoring_method: Mapped[str] = mapped_column(
        String(30), default=MonitoringMethod.HTTP_HTML.value, nullable=False
    )
    monitoring_frequency_minutes: Mapped[int] = mapped_column(
        Integer, default=1440, nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_trusted_source: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    auto_publish_eligible: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    respects_robots_txt: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_checked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_successful_check_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    consecutive_failures: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    monitoring_config: Mapped[dict[str, Any]] = mapped_column(
        JSONType, default=dict, nullable=False
    )

    organisation: Mapped["Organisation | None"] = relationship(back_populates="sources")
    checks: Mapped[list["SourceCheck"]] = relationship(
        back_populates="source", cascade="all, delete-orphan"
    )
    opportunities: Mapped[list["Opportunity"]] = relationship(back_populates="source")
    logs: Mapped[list["AutomationLog"]] = relationship(back_populates="source")


class SourceCheck(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Execution history of individual monitoring checks against a registered source."""

    __tablename__ = "source_checks"

    source_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("source_registry.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(30), default=SourceCheckStatus.SUCCESS.value, nullable=False
    )
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    items_discovered: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    items_new: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    check_metadata: Mapped[dict[str, Any]] = mapped_column(
        "metadata", JSONType, default=dict, nullable=False
    )

    source: Mapped["SourceRegistry"] = relationship(back_populates="checks")
    extraction_jobs: Mapped[list["ExtractionJob"]] = relationship(
        back_populates="source_check"
    )
