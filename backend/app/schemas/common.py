"""Shared response schemas."""

from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    """Standard paginated list envelope."""

    items: list[T]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1)
    total_pages: int = Field(ge=0)


class PlatformStats(BaseModel):
    """Live database statistics for homepage and API consumers."""

    total_published_opportunities: int = Field(ge=0)
    open_opportunities: int = Field(ge=0)
    funding_organisations: int = Field(ge=0)
    opportunities_added_recently: int = Field(ge=0)


class HealthResponse(BaseModel):
    """Service and database readiness response."""

    status: str
    service: str
    environment: str
    database_connected: bool
    database_error: str | None = None
    ai_provider: str
    gemini_configured: bool
