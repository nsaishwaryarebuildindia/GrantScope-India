"""Newsletter subscription request and response schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class NewsletterSubscribeRequest(BaseModel):
    email: EmailStr
    organisation_name: str | None = Field(default=None, max_length=255)
    preferred_categories: list[str] | None = Field(default=None, max_length=15)


class NewsletterSubscribeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    organisation_name: str | None = None
    is_active: bool
    subscribed_at: datetime
    message: str
