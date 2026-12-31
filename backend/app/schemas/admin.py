"""Pydantic v2 schemas for authentication, admin dashboard, source management, and automation monitoring."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas.opportunity import OpportunityDetail


class AdminLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)


class AdminUserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    full_name: str
    role: str
    is_active: bool
    last_login_at: datetime | None = None
    created_at: datetime


class AdminLoginResponse(BaseModel):
    user: AdminUserRead
    expires_in: int
    token_type: str = "bearer"


class AdminUserCreateRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=255)
    password: str = Field(min_length=12, max_length=256)
    role: str = Field(default="reviewer")


class AdminUserUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=255)
    role: str | None = None
    is_active: bool | None = None


class AdminOverviewStats(BaseModel):
    total_opportunities: int
    published_opportunities: int
    pending_approvals: int
    discovered_opportunities: int
    expiring_soon: int
    expired_opportunities: int
    active_sources: int
    total_sources: int
    failed_jobs: int
    pending_verification_count: int


class AdminOpportunityCreate(BaseModel):
    title: str = Field(min_length=3, max_length=500)
    slug: str | None = Field(default=None, max_length=255)
    organisation_name_raw: str | None = Field(default=None, max_length=255)
    organisation_website: str | None = None
    opportunity_type: str = "other"
    category_id: UUID | None = None
    sector_id: UUID | None = None
    short_description: str | None = None
    description: str | None = None
    funding_amount_text: str | None = Field(default=None, max_length=255)
    funding_amount_min: Decimal | None = Field(default=None, ge=0)
    funding_amount_max: Decimal | None = Field(default=None, ge=0)
    currency: str | None = Field(default="INR", max_length=10)
    eligible_applicants: str | None = None
    geographic_eligibility: str | None = None
    state_eligibility: list[str] | None = None
    district_eligibility: list[str] | None = None
    registration_requirements: str | None = None
    required_documents: list[str] | None = None
    opening_date: date | None = None
    application_deadline: date | None = None
    announcement_date: date | None = None
    official_application_url: str | None = None
    original_source_url: str = Field(min_length=8)
    is_featured: bool = False


class AdminOpportunityUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=500)
    organisation_name_raw: str | None = Field(default=None, max_length=255)
    organisation_website: str | None = None
    opportunity_type: str | None = None
    category_id: UUID | None = None
    sector_id: UUID | None = None
    short_description: str | None = None
    description: str | None = None
    funding_amount_text: str | None = Field(default=None, max_length=255)
    funding_amount_min: Decimal | None = Field(default=None, ge=0)
    funding_amount_max: Decimal | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, max_length=10)
    eligible_applicants: str | None = None
    geographic_eligibility: str | None = None
    state_eligibility: list[str] | None = None
    district_eligibility: list[str] | None = None
    registration_requirements: str | None = None
    required_documents: list[str] | None = None
    opening_date: date | None = None
    application_deadline: date | None = None
    announcement_date: date | None = None
    official_application_url: str | None = None
    original_source_url: str | None = None
    is_featured: bool | None = None


class VerificationRecordRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    opportunity_id: UUID
    verifier_type: str
    verified_by_admin_id: UUID | None = None
    decision: str
    source_authentic: bool | None = None
    deadline_verified: bool | None = None
    url_reachable: bool | None = None
    notes: str | None = None
    field_diff: dict[str, Any] | None = None
    created_at: datetime


class AdminOpportunityDetailResponse(BaseModel):
    opportunity: OpportunityDetail
    verification_history: list[VerificationRecordRead]


class PendingChangeReviewItem(BaseModel):
    verification_record_id: UUID
    opportunity_id: UUID
    opportunity_title: str
    opportunity_slug: str
    opportunity_status: str
    admin_approval_status: str
    original_source_url: str
    detected_at: datetime
    notes: str | None = None
    field_diff: dict[str, Any]
    original_values: dict[str, Any]


class ApprovalActionRequest(BaseModel):
    notes: str | None = Field(default=None, max_length=1000)
    source_authentic: bool | None = None
    deadline_verified: bool | None = None
    url_reachable: bool | None = None


class RejectActionRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=1000)


class SourceCheckRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_id: UUID
    started_at: datetime
    completed_at: datetime | None = None
    status: str
    http_status: int | None = None
    items_discovered: int
    items_new: int
    error_message: str | None = None


class SourceRegistryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_name: str
    source_url: str
    source_type: str
    monitoring_method: str
    monitoring_frequency_minutes: int
    is_active: bool
    is_trusted_source: bool
    auto_publish_eligible: bool
    respects_robots_txt: bool
    last_checked_at: datetime | None = None
    last_successful_check_at: datetime | None = None
    consecutive_failures: int
    last_content_change_at: datetime | None = None
    needs_attention: bool = False
    monitoring_config: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class SourceRegistryDetail(SourceRegistryRead):
    recent_checks: list[SourceCheckRead] = []


class SourceCreateRequest(BaseModel):
    source_name: str = Field(min_length=2, max_length=255)
    source_url: str = Field(min_length=8)
    source_type: str = "govt_website"
    monitoring_method: str = "http_html"
    monitoring_frequency_minutes: int = Field(default=1440, ge=15, le=43200)
    is_active: bool = True
    respects_robots_txt: bool = True
    monitoring_config: dict[str, Any] = Field(default_factory=dict)


class SourceUpdateRequest(BaseModel):
    source_name: str | None = Field(default=None, min_length=2, max_length=255)
    source_url: str | None = Field(default=None, min_length=8)
    source_type: str | None = None
    monitoring_method: str | None = None
    monitoring_frequency_minutes: int | None = Field(default=None, ge=15, le=43200)
    is_active: bool | None = None
    respects_robots_txt: bool | None = None
    monitoring_config: dict[str, Any] | None = None


class ExtractionJobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    target_url: str
    job_type: str
    status: str
    attempts: int
    max_attempts: int
    ai_provider: str | None = None
    ai_model: str | None = None
    error_message: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime


class AutomationLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    module_name: str
    level: str
    event_type: str
    message: str
    source_id: UUID | None = None
    opportunity_id: UUID | None = None
    job_id: UUID | None = None
    details: dict[str, Any] | None = None
    created_at: datetime


class AutomationOverview(BaseModel):
    total_sources: int
    active_sources: int
    queued_jobs: int
    processing_jobs: int
    completed_jobs: int
    failed_jobs: int
    pending_verification: int
    recent_checks: list[SourceCheckRead]


class SafeSettingsRead(BaseModel):
    site_name: str
    environment: str
    ai_provider: str
    gemini_configured: bool
    auto_publish_trusted_sources: bool
    worker_respect_robots_txt: bool
    worker_request_timeout_seconds: int
    worker_rate_limit_delay_seconds: float
    access_token_expire_minutes: int
    secret_key_configured: bool
