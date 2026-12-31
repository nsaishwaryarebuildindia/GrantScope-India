"""Category, Sector, and Organisation response schemas."""

from uuid import UUID

from pydantic import BaseModel, ConfigDict


class CategoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    slug: str
    description: str | None = None
    icon: str | None = None
    display_order: int
    is_active: bool
    opportunity_count: int = 0


class SectorRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    slug: str
    description: str | None = None
    is_active: bool
    opportunity_count: int = 0


class OrganisationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    slug: str
    organisation_type: str
    website_url: str | None = None
    description: str | None = None
    headquarters_state: str | None = None
    is_verified: bool
    opportunity_count: int = 0
