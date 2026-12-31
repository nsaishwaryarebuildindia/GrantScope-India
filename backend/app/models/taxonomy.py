"""Category, Sector, and Organisation ORM models."""

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import OrganisationType

if TYPE_CHECKING:
    from app.models.opportunity import Opportunity
    from app.models.source import SourceRegistry


class Category(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Primary funding opportunity categories (10 required categories)."""

    __tablename__ = "categories"

    name: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(150), unique=True, index=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    icon: Mapped[str | None] = mapped_column(String(64), nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    opportunities: Mapped[list["Opportunity"]] = relationship(back_populates="category")


class Sector(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Development sectors used for cross-cutting classification and filtering."""

    __tablename__ = "sectors"

    name: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(150), unique=True, index=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    opportunities: Mapped[list["Opportunity"]] = relationship(back_populates="sector")


class Organisation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Funding organisations (corporates, ministries, statutory boards, foundations)."""

    __tablename__ = "organisations"

    name: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    organisation_type: Mapped[str] = mapped_column(
        String(50), default=OrganisationType.OTHER.value, nullable=False
    )
    website_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    headquarters_state: Mapped[str | None] = mapped_column(String(100), nullable=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    opportunities: Mapped[list["Opportunity"]] = relationship(back_populates="organisation")
    sources: Mapped[list["SourceRegistry"]] = relationship(back_populates="organisation")
