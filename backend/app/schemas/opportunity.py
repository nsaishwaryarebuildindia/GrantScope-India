"""Opportunity list and detail response schemas."""

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class OpportunityRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    slug: str


class OpportunitySummary(BaseModel):
    """Compact listing card schema for search and category pages."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    slug: str
    title: str
    organisation_name: str | None = None
    organisation: OpportunityRef | None = None
    category: OpportunityRef | None = None
    sector: OpportunityRef | None = None
    opportunity_type: str
    short_description: str | None = None
    geographic_eligibility: str | None = None
    state_eligibility: list[str] | None = None
    funding_amount_text: str | None = None
    currency: str | None = None
    opening_date: date | None = None
    application_deadline: date | None = None
    published_at: datetime | None = None
    last_verified_at: datetime | None = None
    eligible_applicants: str | None = None
    original_source_url: str | None = None
    status: str
    is_featured: bool


class OpportunityDetail(OpportunitySummary):
    """Full individual opportunity detail schema."""

    organisation_website: str | None = None
    description: str | None = None
    funding_amount_min: Decimal | None = None
    funding_amount_max: Decimal | None = None
    district_eligibility: list[str] | None = None
    registration_requirements: str | None = None
    required_documents: list[str] | None = None
    opening_date: date | None = None
    announcement_date: date | None = None
    official_application_url: str | None = None
    original_source_url: str
    financial_year: str | None = None
    ai_extraction_confidence: Decimal | None = None
    admin_approval_status: str
    created_at: datetime
    updated_at: datetime
