"""Protected admin API routes for official LinkedIn Company Page OAuth & post sync.

SECURITY & LOCAL DEV DESIGN:
- Frontend (`localhost:3000`) and backend (`127.0.0.1:8000`) do NOT share cookies
  in local development. Therefore, LinkedIn redirects to a frontend callback route
  which forwards `{code, state}` via an authenticated POST to `/oauth/callback`.
- Single-use CSRF `state` is bound to `admin.id` via `services/oauth_state.py`.
- Tokens are encrypted at rest via Fernet (`services/token_encryption.py`) and
  are NEVER returned in API responses or written to logs.
- Sync ONLY reads posts published by the configured organization URN.
- Zero global keyword search, zero scraping, zero auto-publishing.
"""

from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.automation.linkedin_client import LinkedInAPIError, LinkedInPostsClient
from app.automation.linkedin_sync import ingest_linkedin_posts
from app.automation.locks import acquire_distributed_lock, release_distributed_lock
from app.core.config import get_settings
from app.core.database import get_db, utcnow
from app.models.automation import AdminUser, AutomationLog
from app.models.enums import AdminRole, LogLevel
from app.models.linkedin import LinkedInConnection, LinkedInIngestedPost
from app.services.audit_service import log_admin_action
from app.services.oauth_state import (
    STATE_TTL_SECONDS,
    OAuthStateError,
    consume_oauth_state,
    issue_oauth_state,
)
from app.services.token_encryption import (
    TokenEncryptionError,
    decrypt_token,
    encrypt_token,
)

router = APIRouter(prefix="/admin/linkedin", tags=["Admin LinkedIn"])

LINKEDIN_AUTH_URL = "https://www.linkedin.com/oauth/v2/authorization"
LINKEDIN_TOKEN_URL = "https://www.linkedin.com/oauth/v2/accessToken"
DEFAULT_SCOPES = "r_organization_social r_organization_admin"

READ_ROLES = (
    AdminRole.SUPER_ADMIN.value,
    AdminRole.EDITOR.value,
    AdminRole.REVIEWER.value,
    AdminRole.VIEWER.value,
)
SYNC_ROLES = (
    AdminRole.SUPER_ADMIN.value,
    AdminRole.EDITOR.value,
)
SUPER_ROLES = (AdminRole.SUPER_ADMIN.value,)


# --- Schemas ---

class LinkedInStatusResponse(BaseModel):
    configured: bool
    encryption_configured: bool
    connected: bool
    status: str
    organization_name: str | None = None
    organization_urn: str | None = None
    scopes: str | None = None
    token_expires_at: datetime | None = None
    last_sync_at: datetime | None = None
    last_successful_sync_at: datetime | None = None
    last_error: str | None = None
    post_counts: dict[str, int] = Field(default_factory=dict)


class LinkedInOAuthStartResponse(BaseModel):
    authorization_url: str
    state: str
    expires_in_seconds: int


class LinkedInOAuthCallbackRequest(BaseModel):
    code: str = Field(min_length=4, max_length=2048)
    state: str = Field(min_length=16, max_length=256)


class LinkedInSyncResponse(BaseModel):
    received: int
    staged: int
    change_detected: int
    duplicate: int
    non_funding_skipped: int
    failed: int


class LinkedInIngestedPostRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    post_urn: str
    post_url: str | None = None
    published_at_linkedin: datetime | None = None
    extraction_status: str
    opportunity_id: UUID | None = None
    created_at: datetime


# --- Helpers ---

def _config_flags() -> tuple[bool, bool]:
    s = get_settings()
    oauth_ok = all(
        bool(v and v.strip())
        for v in (
            s.linkedin_client_id,
            s.linkedin_client_secret,
            s.linkedin_redirect_uri,
            s.linkedin_organization_id,
        )
    )
    enc_ok = bool(
        s.linkedin_token_encryption_key
        and s.linkedin_token_encryption_key.strip()
        and not s.linkedin_token_encryption_key.strip().startswith("CHANGE_ME")
    )
    return oauth_ok, enc_ok


def _configured_org_urn() -> str:
    raw = get_settings().linkedin_organization_id.strip()
    if raw.startswith("urn:li:organization:"):
        return raw
    return f"urn:li:organization:{raw}"


def _build_status_response(db: Session) -> LinkedInStatusResponse:
    oauth_ok, enc_ok = _config_flags()
    conn = db.scalar(
        select(LinkedInConnection).order_by(LinkedInConnection.created_at.desc())
    )
    if conn is None:
        return LinkedInStatusResponse(
            configured=oauth_ok,
            encryption_configured=enc_ok,
            connected=False,
            status="disconnected",
            post_counts={"total": 0},
        )

    rows = db.execute(
        select(LinkedInIngestedPost.extraction_status, func.count(LinkedInIngestedPost.id))
        .where(LinkedInIngestedPost.connection_id == conn.id)
        .group_by(LinkedInIngestedPost.extraction_status)
    ).all()
    counts: dict[str, int] = {str(k): int(v) for k, v in rows}
    counts["total"] = sum(counts.values())

    return LinkedInStatusResponse(
        configured=oauth_ok,
        encryption_configured=enc_ok,
        connected=conn.status == "connected" and bool(conn.access_token_encrypted),
        status=conn.status,
        organization_name=conn.organization_name,
        organization_urn=conn.organization_urn,
        scopes=conn.scopes,
        token_expires_at=conn.token_expires_at,
        last_sync_at=conn.last_sync_at,
        last_successful_sync_at=conn.last_successful_sync_at,
        last_error=conn.last_error,
        post_counts=counts,
    )


def exchange_authorization_code(code: str) -> dict[str, object]:
    """Exchange an OAuth authorization code with LinkedIn's official token endpoint.

    Kept as a dedicated helper so automated tests can mock it without live calls.
    Never logs authorization codes, client secrets, or tokens.
    """
    s = get_settings()
    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(
                LINKEDIN_TOKEN_URL,
                data={
                    "grant_type": "authorization_code",
                    "code": code,
                    "redirect_uri": s.linkedin_redirect_uri.strip(),
                    "client_id": s.linkedin_client_id.strip(),
                    "client_secret": s.linkedin_client_secret.strip(),
                },
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
    except httpx.TimeoutException as exc:
        raise LinkedInAPIError(
            "LinkedIn token exchange timed out.",
            error_category="timeout",
        ) from exc
    except httpx.RequestError as exc:
        raise LinkedInAPIError(
            f"LinkedIn token exchange network error ({type(exc).__name__}).",
            error_category="network_error",
        ) from exc

    if resp.status_code in (400, 401):
        raise LinkedInAPIError(
            "LinkedIn rejected the authorization code or OAuth configuration.",
            status_code=resp.status_code,
            error_category="unauthorized",
        )
    if resp.status_code == 429:
        raise LinkedInAPIError(
            "LinkedIn rate limit exceeded during token exchange.",
            status_code=429,
            error_category="rate_limited",
        )
    if resp.status_code >= 400:
        raise LinkedInAPIError(
            f"LinkedIn token endpoint returned HTTP {resp.status_code}.",
            status_code=resp.status_code,
            error_category="api_error",
        )

    data = resp.json()
    if not isinstance(data, dict) or not data.get("access_token"):
        raise LinkedInAPIError(
            "LinkedIn token response did not contain an access token.",
            error_category="invalid_response",
        )
    return data


def get_linkedin_posts_client() -> LinkedInPostsClient:
    """Dependency provider for LinkedInPostsClient (easily overridden in tests)."""
    return LinkedInPostsClient()


# --- Routes ---

@router.get("/status", response_model=LinkedInStatusResponse)
def linkedin_status(
    db: Session = Depends(get_db),
    _admin: AdminUser = Depends(require_roles(*READ_ROLES)),
) -> LinkedInStatusResponse:
    return _build_status_response(db)


@router.get("/oauth/start", response_model=LinkedInOAuthStartResponse)
def linkedin_oauth_start(
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_roles(*SUPER_ROLES)),
) -> LinkedInOAuthStartResponse:
    oauth_ok, enc_ok = _config_flags()
    if not oauth_ok or not enc_ok:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="LinkedIn OAuth credentials or token encryption key are not configured.",
        )

    try:
        state = issue_oauth_state(admin.id, ttl_seconds=STATE_TTL_SECONDS)
    except OAuthStateError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    s = get_settings()
    params = urlencode(
        {
            "response_type": "code",
            "client_id": s.linkedin_client_id.strip(),
            "redirect_uri": s.linkedin_redirect_uri.strip(),
            "state": state,
            "scope": DEFAULT_SCOPES,
        }
    )
    log_admin_action(
        db,
        event_type="linkedin_oauth_started",
        message="Initiated LinkedIn OAuth authorization flow.",
        admin_id=admin.id,
    )
    db.commit()

    return LinkedInOAuthStartResponse(
        authorization_url=f"{LINKEDIN_AUTH_URL}?{params}",
        state=state,
        expires_in_seconds=STATE_TTL_SECONDS,
    )


@router.post("/oauth/callback", response_model=LinkedInStatusResponse)
def linkedin_oauth_callback(
    payload: LinkedInOAuthCallbackRequest,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_roles(*SUPER_ROLES)),
) -> LinkedInStatusResponse:
    oauth_ok, enc_ok = _config_flags()
    if not oauth_ok or not enc_ok:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="LinkedIn OAuth credentials or token encryption key are not configured.",
        )

    try:
        consume_oauth_state(payload.state, admin.id)
    except OAuthStateError as exc:
        log_admin_action(
            db,
            event_type="linkedin_oauth_state_rejected",
            message="Rejected invalid, expired, reused, or mismatched LinkedIn OAuth state.",
            admin_id=admin.id,
            level=LogLevel.WARNING.value,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    try:
        token_data = exchange_authorization_code(payload.code.strip())
    except LinkedInAPIError as exc:
        http_code = (
            status.HTTP_429_TOO_MANY_REQUESTS
            if exc.status_code == 429
            else status.HTTP_401_UNAUTHORIZED
            if exc.status_code == 401
            else status.HTTP_502_BAD_GATEWAY
        )
        log_admin_action(
            db,
            event_type="linkedin_oauth_exchange_failed",
            message=f"LinkedIn token exchange failed ({exc.error_category}).",
            admin_id=admin.id,
            level=LogLevel.ERROR.value,
        )
        db.commit()
        raise HTTPException(status_code=http_code, detail=str(exc)) from exc

    try:
        access_enc = encrypt_token(str(token_data["access_token"]))
        refresh_raw = token_data.get("refresh_token")
        refresh_enc = encrypt_token(str(refresh_raw)) if refresh_raw else None
    except TokenEncryptionError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    now = utcnow()
    expires_in = token_data.get("expires_in")
    refresh_expires_in = token_data.get("refresh_token_expires_in")
    token_exp = (
        now + timedelta(seconds=int(expires_in))
        if isinstance(expires_in, (int, float))
        else None
    )
    refresh_exp = (
        now + timedelta(seconds=int(refresh_expires_in))
        if isinstance(refresh_expires_in, (int, float))
        else None
    )

    org_urn = _configured_org_urn()
    conn = db.scalar(
        select(LinkedInConnection).where(LinkedInConnection.organization_urn == org_urn)
    )
    if conn is None:
        conn = LinkedInConnection(
            organization_urn=org_urn,
            organization_name="Rebuild India Foundation",
        )
        db.add(conn)

    conn.connected_by_admin_id = admin.id
    conn.access_token_encrypted = access_enc
    conn.refresh_token_encrypted = refresh_enc
    conn.token_expires_at = token_exp
    conn.refresh_token_expires_at = refresh_exp
    conn.scopes = str(token_data.get("scope") or DEFAULT_SCOPES)
    conn.status = "connected"
    conn.last_error = None

    log_admin_action(
        db,
        event_type="linkedin_connected",
        message=f"Connected LinkedIn Company Page ({org_urn}).",
        admin_id=admin.id,
    )
    db.commit()
    return _build_status_response(db)


@router.post("/disconnect", response_model=LinkedInStatusResponse)
def linkedin_disconnect(
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_roles(*SUPER_ROLES)),
) -> LinkedInStatusResponse:
    conn = db.scalar(
        select(LinkedInConnection).order_by(LinkedInConnection.created_at.desc())
    )
    if conn is not None:
        conn.access_token_encrypted = None
        conn.refresh_token_encrypted = None
        conn.token_expires_at = None
        conn.refresh_token_expires_at = None
        conn.status = "disconnected"
        conn.last_error = None

    log_admin_action(
        db,
        event_type="linkedin_disconnected",
        message="Disconnected LinkedIn Company Page and cleared stored tokens.",
        admin_id=admin.id,
    )
    db.commit()
    return _build_status_response(db)


@router.post("/sync", response_model=LinkedInSyncResponse)
def linkedin_manual_sync(
    count: int = Query(default=20, ge=1, le=50),
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_roles(*SYNC_ROLES)),
    posts_client: LinkedInPostsClient = Depends(get_linkedin_posts_client),
) -> LinkedInSyncResponse:
    conn = db.scalar(
        select(LinkedInConnection).order_by(LinkedInConnection.created_at.desc())
    )
    if conn is None or conn.status != "connected" or not conn.access_token_encrypted:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="LinkedIn Company Page is not connected.",
        )

    if conn.token_expires_at is not None:
        exp = conn.token_expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp <= datetime.now(timezone.utc):
            conn.status = "token_expired"
            conn.last_error = "LinkedIn access token has expired. Please reconnect."
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=conn.last_error,
            )

    try:
        access_token = decrypt_token(conn.access_token_encrypted)
    except TokenEncryptionError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    lock_handle = acquire_distributed_lock(f"linkedin:sync:{conn.id}", ttl_seconds=300)
    if lock_handle is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A LinkedIn sync is already running for this Company Page.",
        )

    try:
        try:
            posts = posts_client.list_organization_posts(
                organization_urn=conn.organization_urn,
                access_token=access_token,
                count=count,
            )
        except LinkedInAPIError as exc:
            conn.last_sync_at = utcnow()
            conn.last_error = str(exc)
            if exc.status_code == 401:
                conn.status = "token_expired"
                http_code = status.HTTP_401_UNAUTHORIZED
            elif exc.status_code == 403:
                conn.status = "error"
                http_code = status.HTTP_403_FORBIDDEN
            elif exc.status_code == 429:
                http_code = status.HTTP_429_TOO_MANY_REQUESTS
            else:
                http_code = status.HTTP_502_BAD_GATEWAY

            log_admin_action(
                db,
                event_type="linkedin_sync_failed",
                message=f"LinkedIn manual sync failed ({exc.error_category}).",
                admin_id=admin.id,
                level=LogLevel.ERROR.value,
            )
            db.commit()
            raise HTTPException(status_code=http_code, detail=str(exc)) from exc

        summary = ingest_linkedin_posts(db, connection=conn, posts=posts)
        return LinkedInSyncResponse(**summary)
    finally:
        release_distributed_lock(lock_handle)


@router.get("/history")
def linkedin_sync_history(
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _admin: AdminUser = Depends(require_roles(*READ_ROLES)),
) -> list[dict[str, object]]:
    """Return persisted LinkedIn connection and sync history entries."""
    events = (
        "linkedin_sync_completed",
        "linkedin_sync_failed",
        "linkedin_connected",
        "linkedin_disconnected",
    )
    rows = db.scalars(
        select(AutomationLog)
        .where(AutomationLog.event_type.in_(events))
        .order_by(AutomationLog.created_at.desc())
        .limit(limit)
    ).all()
    return [
        {
            "id": str(r.id),
            "level": r.level,
            "event_type": r.event_type,
            "message": r.message,
            "details": r.details,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/posts", response_model=list[LinkedInIngestedPostRead])
def linkedin_list_posts(
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
    _admin: AdminUser = Depends(require_roles(*READ_ROLES)),
) -> list[LinkedInIngestedPostRead]:
    rows = db.scalars(
        select(LinkedInIngestedPost)
        .order_by(LinkedInIngestedPost.created_at.desc())
        .limit(limit)
    ).all()
    return [LinkedInIngestedPostRead.model_validate(r) for r in rows]
