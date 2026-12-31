"""Application configuration loaded exclusively from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Typed application settings. Never hardcode real secrets or API keys."""

    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # General / Branding
    site_name: str = Field(default="GrantScope India")
    environment: str = Field(default="development")
    debug: bool = Field(default=False)

    # API
    api_host: str = Field(default="0.0.0.0")
    api_port: int = Field(default=8000, ge=1, le=65535)
    api_v1_prefix: str = Field(default="/api/v1")
    cors_origins: str = Field(default="http://localhost:3000,http://127.0.0.1:3000")

    # Database (PostgreSQL / Supabase; SQLite supported for local tests)
    database_url: str = Field(
        default="postgresql+psycopg://postgres:CHANGE_ME@localhost:5432/csr_grant_platform"
    )

    # Optional Supabase server-side settings
    supabase_url: str = Field(default="")
    supabase_anon_key: str = Field(default="")
    supabase_service_role_key: str = Field(default="")

    # Security & Auth (Stage 3)
    secret_key: str = Field(default="")
    jwt_algorithm: str = Field(default="HS256")
    access_token_expire_minutes: int = Field(default=30, ge=1)
    refresh_token_expire_days: int = Field(default=7, ge=1)

    # AI Provider (Stage 5 — backend/worker only)
    ai_provider: str = Field(default="gemini")
    gemini_api_key: str = Field(default="")
    gemini_model: str = Field(default="gemini-3.5-flash-lite")

    # Automation Worker Settings (Stage 4–6)
    worker_user_agent: str = Field(
        default="GrantScopeIndiaBot/1.0 (+https://example.org/bot)"
    )
    worker_request_timeout_seconds: int = Field(default=20, ge=1, le=120)
    worker_rate_limit_delay_seconds: float = Field(default=2.0, ge=0.0)
    worker_respect_robots_txt: bool = Field(default=True)
    auto_publish_trusted_sources: bool = Field(default=False)
    scheduler_enabled: bool = Field(default=False)
    scheduler_interval_seconds: int = Field(default=300, ge=30, le=86400)

    # Rate Limiting & Proxy Settings (Phase 10)
    rate_limit_backend: str = Field(default="memory")  # "memory" | "redis" | "disabled"
    redis_url: str = Field(default="")
    trust_proxy_headers: bool = Field(default=False)

    # Email / Resend API
    resend_api_key: str = Field(default="")
    resend_from_email: str = Field(default="onboarding@resend.dev")

    # Official LinkedIn Company Page Integration (Phase 2B — optional, inactive until approved)
    linkedin_client_id: str = Field(default="")
    linkedin_client_secret: str = Field(default="")
    linkedin_redirect_uri: str = Field(default="")
    linkedin_organization_id: str = Field(default="")
    linkedin_api_version: str = Field(default="202611")
    linkedin_token_encryption_key: str = Field(default="")

    # Private NGO Document Storage (Cloudflare R2 / S3-compatible; disabled until configured)
    storage_backend: str = Field(default="disabled")  # "disabled" | "memory" | "s3"
    storage_endpoint_url: str = Field(default="")
    storage_bucket: str = Field(default="")
    storage_access_key_id: str = Field(default="")
    storage_secret_access_key: str = Field(default="")
    storage_region: str = Field(default="auto")
    storage_max_upload_bytes: int = Field(default=5 * 1024 * 1024, ge=1024, le=10 * 1024 * 1024)
    storage_presign_ttl_seconds: int = Field(default=120, ge=30, le=600)

    @field_validator("api_v1_prefix")
    @classmethod
    def normalize_prefix(cls, value: str) -> str:
        value = value.strip()
        if not value.startswith("/"):
            value = f"/{value}"
        return value.rstrip("/") or "/api/v1"

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def gemini_configured(self) -> bool:
        return bool(self.gemini_api_key and self.gemini_api_key.strip())

    @property
    def resend_configured(self) -> bool:
        return bool(self.resend_api_key and self.resend_api_key.strip())


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
