"""Phase 4 & 5: NGO Portal API (auth, profile, recommendations, saved opps, applications, notifications)."""

from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

import jwt
from fastapi import APIRouter, Depends, File, HTTPException, Request, Response, UploadFile, status
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.automation.freshness import india_today
from app.core.config import get_settings
from app.core.database import get_db, utcnow
from app.core.rate_limit import check_rate_limit
from app.core.security import hash_password, require_secret_key, verify_password
from app.models.enums import AdminApprovalStatus, OpportunityStatus
from app.models.ngo import (
    NGODocument,
    NGOProfile,
    NGOUser,
    Notification,
    OpportunityApplication,
    SavedOpportunity,
)
from app.models.opportunity import Opportunity
from app.services.email_service import (
    send_email_verification_email,
    send_ngo_welcome_email,
    send_password_reset_email,
)
from app.services.matching_service import evaluate_match
from app.services.notification_service import get_notification_provider
from app.services.opportunity_service import serialize_opportunity_summary
from app.services.storage_service import (
    DocumentValidationError,
    StorageError,
    StorageNotConfiguredError,
    VALID_DOC_TYPES,
    build_object_key,
    get_storage_backend,
    validate_and_inspect_document,
)

router = APIRouter(prefix="/ngo", tags=["NGO Portal"])

NGO_COOKIE_NAME = "grantscope_ngo_token"


def _create_ngo_token(user_id: UUID) -> tuple[str, int]:
    settings = get_settings()
    secret = require_secret_key()
    expires = timedelta(minutes=settings.access_token_expire_minutes)
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "scope": "ngo",
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + expires).timestamp()),
    }
    return jwt.encode(payload, secret, algorithm=settings.jwt_algorithm), int(expires.total_seconds())


def get_current_ngo(request: Request, db: Session = Depends(get_db)) -> NGOUser:
    auth_header = request.headers.get("Authorization", "")
    token = auth_header[7:].strip() if auth_header.lower().startswith("bearer ") else request.cookies.get(NGO_COOKIE_NAME)
    if not token:
        raise HTTPException(status_code=401, detail="NGO authentication required.")
    try:
        settings = get_settings()
        payload = jwt.decode(token, require_secret_key(), algorithms=[settings.jwt_algorithm])
        if payload.get("scope") != "ngo":
            raise jwt.InvalidTokenError("Invalid scope.")
        user_id = UUID(str(payload["sub"]))
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired NGO session.") from exc

    user = db.scalar(
        select(NGOUser).options(joinedload(NGOUser.profile)).where(NGOUser.id == user_id)
    )
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="NGO account inactive or missing.")
    return user


def require_verified_ngo(user: NGOUser = Depends(get_current_ngo)) -> NGOUser:
    """Block unverified NGO accounts from funding-related workspace endpoints."""
    if not user.is_email_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email verification required to access funding workspace features. Please verify your email address.",
        )
    return user


# --- Schemas ---

def _create_email_verification_token(user: NGOUser) -> str:
    """Create a 24-hour signed email verification token bound to user ID and email."""
    settings = get_settings()
    secret = require_secret_key()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "email": user.email,
        "scope": "ngo_email_verify",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=24)).timestamp()),
    }
    return jwt.encode(payload, secret, algorithm=settings.jwt_algorithm)


def _create_password_reset_token(user: NGOUser) -> str:
    """Create a short-lived signed reset token bound to the current password hash."""
    settings = get_settings()
    secret = require_secret_key()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "scope": "ngo_password_reset",
        "pwd_sig": user.hashed_password[:12],
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=30)).timestamp()),
    }
    return jwt.encode(payload, secret, algorithm=settings.jwt_algorithm)


def _get_published_opportunity_or_404(db: Session, opportunity_id: UUID) -> Opportunity:
    opp = db.scalar(
        select(Opportunity).where(
            Opportunity.id == opportunity_id,
            Opportunity.status == OpportunityStatus.PUBLISHED.value,
            Opportunity.admin_approval_status == AdminApprovalStatus.APPROVED.value,
        )
    )
    if opp is None:
        raise HTTPException(status_code=404, detail="Published opportunity not found.")
    return opp


class NGORegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=255)
    organisation_name: str = Field(min_length=2, max_length=255)
    password: str = Field(min_length=10, max_length=256)


class NGOLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)


class NGOProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    organisation_name: str
    organisation_type: str
    registration_type: str | None = None
    registration_number: str | None = None
    year_established: int | None = None
    state: str | None = None
    districts: list[str] | None = None
    focus_sectors: list[str] | None = None
    capabilities_summary: str | None = None
    annual_budget_band: str | None = None
    website_url: str | None = None
    has_12a: bool
    has_80g: bool
    has_csr1: bool
    has_fcra: bool


class NGOProfileUpdate(BaseModel):
    organisation_name: str | None = Field(default=None, min_length=2, max_length=255)
    organisation_type: str | None = None
    registration_type: str | None = None
    registration_number: str | None = None
    year_established: int | None = Field(default=None, ge=1800, le=2100)
    state: str | None = None
    districts: list[str] | None = None
    focus_sectors: list[str] | None = None
    capabilities_summary: str | None = None
    annual_budget_band: str | None = None
    website_url: str | None = None
    has_12a: bool | None = None
    has_80g: bool | None = None
    has_csr1: bool | None = None
    has_fcra: bool | None = None

    @field_validator("website_url")
    @classmethod
    def validate_website_url(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        cleaned = value.strip()
        if not (cleaned.startswith("https://") or cleaned.startswith("http://")):
            raise ValueError("Website URL must start with http:// or https://.")
        return cleaned


class NGOForgotPasswordRequest(BaseModel):
    email: EmailStr


class NGOResetPasswordRequest(BaseModel):
    token: str = Field(min_length=10, max_length=2000)
    new_password: str = Field(min_length=10, max_length=256)


class NGOUserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    email: str
    full_name: str
    is_active: bool
    is_email_verified: bool = True
    email_verified_at: datetime | None = None
    notify_funding_alerts: bool = True
    notify_application_updates: bool = True
    profile: NGOProfileRead | None = None


class NGOVerifyEmailRequest(BaseModel):
    token: str = Field(min_length=10, max_length=2000)


class NGOResendVerificationRequest(BaseModel):
    email: EmailStr


class NGOPreferencesUpdate(BaseModel):
    notify_funding_alerts: bool | None = None
    notify_application_updates: bool | None = None


class SavedOppRequest(BaseModel):
    opportunity_id: UUID
    notes: str | None = Field(default=None, max_length=1000)


class ApplicationUpsertRequest(BaseModel):
    opportunity_id: UUID
    status: str = Field(default="interested")
    notes: str | None = Field(default=None, max_length=2000)


class NotificationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    category: str
    title: str
    message: str
    channel: str
    delivery_status: str
    is_read: bool
    delivered_at: datetime


class NGODocumentRead(BaseModel):
    """Public-to-owner document metadata. Never exposes private object keys."""

    model_config = ConfigDict(from_attributes=True)
    id: UUID
    document_type: str
    original_filename: str
    content_type: str
    file_size_bytes: int
    sha256_checksum: str
    security_scan_status: str
    verification_status: str
    verified_at: datetime | None = None
    rejection_reason: str | None = None
    created_at: datetime
    updated_at: datetime


# --- Auth Endpoints ---

@router.post("/register", response_model=NGOUserRead, status_code=status.HTTP_201_CREATED)
def ngo_register(
    payload: NGORegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    check_rate_limit(request, scope="ngo_register", max_requests=10, window_seconds=60)
    email = str(payload.email).strip().lower()
    if db.scalar(select(NGOUser).where(NGOUser.email == email)) is not None:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    user = NGOUser(
        email=email,
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        is_active=True,
        is_email_verified=False,
        email_verified_at=None,
        notify_funding_alerts=True,
        notify_application_updates=True,
    )
    db.add(user)
    db.flush()

    profile = NGOProfile(
        ngo_user_id=user.id,
        organisation_name=payload.organisation_name.strip(),
        organisation_type="ngo",
    )
    db.add(profile)
    db.commit()
    db.refresh(user)
    db.refresh(profile)

    # Send welcome in-app notification via configured provider.
    get_notification_provider().send(
        db,
        recipient_type="ngo",
        recipient_id=user.id,
        category="announcement",
        title="Welcome to GrantScope India",
        message="Verify your email address and complete your organisation profile to receive tailored funding alerts.",
    )
    # Non-blocking Resend verification & welcome emails only when configured.
    settings = get_settings()
    if settings.resend_api_key.strip():
        try:
            verify_token = _create_email_verification_token(user)
            frontend_base = (
                settings.cors_origin_list[0] if settings.cors_origin_list else "http://localhost:3000"
            ).rstrip("/")
            verify_url = f"{frontend_base}/ngo/verify-email?token={verify_token}"
            send_email_verification_email(user.email, user.full_name, verify_url)
        except RuntimeError:
            pass
        send_ngo_welcome_email(user.email, user.full_name, profile.organisation_name)

    try:
        token, expires_in = _create_ngo_token(user.id)
        response.set_cookie(
            key=NGO_COOKIE_NAME,
            value=token,
            httponly=True,
            samesite="lax",
            secure=settings.environment.lower() == "production",
            max_age=expires_in,
            path="/",
        )
    except RuntimeError:
        pass

    return NGOUserRead(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        is_active=user.is_active,
        is_email_verified=user.is_email_verified,
        email_verified_at=user.email_verified_at,
        notify_funding_alerts=user.notify_funding_alerts,
        notify_application_updates=user.notify_application_updates,
        profile=NGOProfileRead.model_validate(profile),
    )


@router.post("/login")
def ngo_login(
    payload: NGOLoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    check_rate_limit(request, scope="ngo_login", max_requests=15, window_seconds=60)
    email = str(payload.email).strip().lower()
    user = db.scalar(
        select(NGOUser).options(joinedload(NGOUser.profile)).where(NGOUser.email == email)
    )
    if user is None or not user.is_active or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    try:
        token, expires_in = _create_ngo_token(user.id)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    user.last_login_at = utcnow()
    db.commit()

    settings = get_settings()
    response.set_cookie(
        key=NGO_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=settings.environment.lower() == "production",
        max_age=expires_in,
        path="/",
    )
    return {
        "user": NGOUserRead.model_validate(user),
        "expires_in": expires_in,
    }


@router.post("/logout")
def ngo_logout(response: Response):
    response.delete_cookie(key=NGO_COOKIE_NAME, path="/")
    return {"message": "Logged out."}


@router.get("/me", response_model=NGOUserRead)
def ngo_me(user: NGOUser = Depends(get_current_ngo)):
    return NGOUserRead.model_validate(user)


@router.post("/verify-email")
def ngo_verify_email(
    payload: NGOVerifyEmailRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Verify an NGO email address using a signed, single-use, 24-hour token."""
    check_rate_limit(request, scope="ngo_verify_email", max_requests=10, window_seconds=60)
    settings = get_settings()
    try:
        decoded = jwt.decode(
            payload.token,
            require_secret_key(),
            algorithms=[settings.jwt_algorithm],
        )
        if decoded.get("scope") != "ngo_email_verify":
            raise jwt.InvalidTokenError("Invalid token scope.")
        user_id = UUID(str(decoded["sub"]))
        token_email = str(decoded.get("email", "")).strip().lower()
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Invalid or expired email verification token.") from exc

    user = db.scalar(select(NGOUser).where(NGOUser.id == user_id, NGOUser.is_active.is_(True)))
    if user is None or user.email.lower() != token_email:
        raise HTTPException(status_code=400, detail="Invalid or expired email verification token.")
    if user.is_email_verified:
        raise HTTPException(status_code=400, detail="This verification link has already been used.")

    user.is_email_verified = True
    user.email_verified_at = utcnow()
    db.commit()
    return {"message": "Email verified successfully. Funding alerts are now active."}


@router.post("/resend-verification")
def ngo_resend_verification(
    payload: NGOResendVerificationRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Rate-limited verification email resend with generic non-enumerating response."""
    check_rate_limit(request, scope="ngo_resend_verification", max_requests=3, window_seconds=60)
    email = str(payload.email).strip().lower()
    user = db.scalar(
        select(NGOUser).where(
            NGOUser.email == email,
            NGOUser.is_active.is_(True),
            NGOUser.is_email_verified.is_(False),
        )
    )
    if user is not None:
        settings = get_settings()
        if settings.resend_api_key.strip():
            try:
                token = _create_email_verification_token(user)
                frontend_base = (
                    settings.cors_origin_list[0] if settings.cors_origin_list else "http://localhost:3000"
                ).rstrip("/")
                verify_url = f"{frontend_base}/ngo/verify-email?token={token}"
                send_email_verification_email(user.email, user.full_name, verify_url)
            except RuntimeError:
                pass
    return {
        "message": "If an unverified active account exists for this email, a verification link has been sent."
    }


@router.put("/preferences", response_model=NGOUserRead)
def update_ngo_preferences(
    payload: NGOPreferencesUpdate,
    user: NGOUser = Depends(get_current_ngo),
    db: Session = Depends(get_db),
):
    """Update optional email notification preferences (security emails are never suppressed)."""
    updates = payload.model_dump(exclude_unset=True)
    for field, val in updates.items():
        if val is not None:
            setattr(user, field, val)
    db.commit()
    db.refresh(user)
    return NGOUserRead.model_validate(user)


@router.post("/forgot-password")
def ngo_forgot_password(
    payload: NGOForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Send a short-lived password reset link if the email belongs to an active NGO account."""
    check_rate_limit(request, scope="ngo_forgot_password", max_requests=5, window_seconds=60)
    email = str(payload.email).strip().lower()
    user = db.scalar(select(NGOUser).where(NGOUser.email == email, NGOUser.is_active.is_(True)))
    if user is not None:
        settings = get_settings()
        try:
            token = _create_password_reset_token(user)
            frontend_base = (settings.cors_origin_list[0] if settings.cors_origin_list else "http://localhost:3000").rstrip("/")
            reset_url = f"{frontend_base}/ngo/reset-password?token={token}"
            if settings.resend_api_key.strip():
                send_password_reset_email(user.email, reset_url)
        except RuntimeError:
            pass
    # Always return a generic message to prevent email enumeration.
    return {
        "message": "If an active account exists for this email, password reset instructions have been sent."
    }


@router.post("/reset-password")
def ngo_reset_password(
    payload: NGOResetPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Verify a signed single-use password reset token and update the NGO password."""
    check_rate_limit(request, scope="ngo_reset_password", max_requests=10, window_seconds=60)
    settings = get_settings()
    try:
        decoded = jwt.decode(
            payload.token,
            require_secret_key(),
            algorithms=[settings.jwt_algorithm],
        )
        if decoded.get("scope") != "ngo_password_reset":
            raise jwt.InvalidTokenError("Invalid token scope.")
        user_id = UUID(str(decoded["sub"]))
        pwd_sig = str(decoded.get("pwd_sig", ""))
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Invalid or expired password reset token.") from exc

    user = db.scalar(select(NGOUser).where(NGOUser.id == user_id, NGOUser.is_active.is_(True)))
    if user is None or user.hashed_password[:12] != pwd_sig:
        raise HTTPException(status_code=400, detail="Invalid or expired password reset token.")

    user.hashed_password = hash_password(payload.new_password)
    db.commit()
    return {"message": "Password updated successfully. You can now sign in."}


# --- Profile ---

@router.put("/profile", response_model=NGOProfileRead)
def update_ngo_profile(
    payload: NGOProfileUpdate,
    user: NGOUser = Depends(get_current_ngo),
    db: Session = Depends(get_db),
):
    profile = user.profile
    if profile is None:
        profile = NGOProfile(ngo_user_id=user.id, organisation_name=user.full_name)
        db.add(profile)
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(profile, field, val)
    db.commit()
    db.refresh(profile)
    return NGOProfileRead.model_validate(profile)


# --- Recommendations & Matching (Phase 5) ---

@router.get("/recommendations")
def ngo_recommendations(
    user: NGOUser = Depends(require_verified_ngo),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    if user.profile is None:
        return []
    today = india_today()
    opps = (
        db.scalars(
            select(Opportunity)
            .options(
                joinedload(Opportunity.organisation),
                joinedload(Opportunity.category),
                joinedload(Opportunity.sector),
            )
            .where(
                Opportunity.status == OpportunityStatus.PUBLISHED.value,
                Opportunity.admin_approval_status == AdminApprovalStatus.APPROVED.value,
                or_(
                    Opportunity.application_deadline.is_(None),
                    Opportunity.application_deadline >= today,
                ),
            )
            .order_by(Opportunity.published_at.desc())
            .limit(50)
        )
        .unique()
        .all()
    )
    results = []
    for opp in opps:
        match = evaluate_match(user.profile, opp)
        results.append(
            {
                "opportunity": serialize_opportunity_summary(opp).model_dump(mode="json"),
                **match,
            }
        )
    results.sort(key=lambda x: x["match_score"], reverse=True)
    return results


# --- Saved Opportunities ---

@router.get("/saved")
def list_saved(user: NGOUser = Depends(require_verified_ngo), db: Session = Depends(get_db)):
    rows = (
        db.scalars(
            select(SavedOpportunity)
            .options(
                joinedload(SavedOpportunity.opportunity).joinedload(Opportunity.organisation),
                joinedload(SavedOpportunity.opportunity).joinedload(Opportunity.category),
                joinedload(SavedOpportunity.opportunity).joinedload(Opportunity.sector),
            )
            .where(SavedOpportunity.ngo_user_id == user.id)
            .order_by(SavedOpportunity.created_at.desc())
        )
        .unique()
        .all()
    )
    return [
        {
            "id": str(r.id),
            "notes": r.notes,
            "opportunity": serialize_opportunity_summary(r.opportunity).model_dump(mode="json"),
            "saved_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/saved", status_code=status.HTTP_201_CREATED)
def save_opportunity(
    payload: SavedOppRequest,
    user: NGOUser = Depends(require_verified_ngo),
    db: Session = Depends(get_db),
):
    _get_published_opportunity_or_404(db, payload.opportunity_id)
    existing = db.scalar(
        select(SavedOpportunity).where(
            SavedOpportunity.ngo_user_id == user.id,
            SavedOpportunity.opportunity_id == payload.opportunity_id,
        )
    )
    if existing:
        existing.notes = payload.notes
        db.commit()
        return {"id": str(existing.id), "status": "updated"}
    row = SavedOpportunity(ngo_user_id=user.id, opportunity_id=payload.opportunity_id, notes=payload.notes)
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": str(row.id), "status": "saved"}


@router.delete("/saved/{opportunity_id}")
def remove_saved(
    opportunity_id: UUID,
    user: NGOUser = Depends(require_verified_ngo),
    db: Session = Depends(get_db),
):
    row = db.scalar(
        select(SavedOpportunity).where(
            SavedOpportunity.ngo_user_id == user.id,
            SavedOpportunity.opportunity_id == opportunity_id,
        )
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Saved opportunity not found.")
    db.delete(row)
    db.commit()
    return {"status": "removed"}


# --- Application Tracking ---

VALID_APP_STATUSES = {
    "interested",
    "preparing",
    "applied",
    "submitted",
    "under_review",
    "awarded",
    "rejected",
    "withdrawn",
}


@router.get("/applications")
def list_applications(user: NGOUser = Depends(require_verified_ngo), db: Session = Depends(get_db)):
    rows = (
        db.scalars(
            select(OpportunityApplication)
            .options(
                joinedload(OpportunityApplication.opportunity).joinedload(Opportunity.organisation),
                joinedload(OpportunityApplication.opportunity).joinedload(Opportunity.category),
                joinedload(OpportunityApplication.opportunity).joinedload(Opportunity.sector),
            )
            .where(OpportunityApplication.ngo_user_id == user.id)
            .order_by(OpportunityApplication.updated_at.desc())
        )
        .unique()
        .all()
    )
    return [
        {
            "id": str(r.id),
            "status": r.status,
            "notes": r.notes,
            "submitted_at": r.submitted_at.isoformat() if r.submitted_at else None,
            "opportunity": serialize_opportunity_summary(r.opportunity).model_dump(mode="json"),
        }
        for r in rows
    ]


@router.post("/applications")
def upsert_application(
    payload: ApplicationUpsertRequest,
    user: NGOUser = Depends(require_verified_ngo),
    db: Session = Depends(get_db),
):
    if payload.status not in VALID_APP_STATUSES:
        raise HTTPException(status_code=400, detail=f"Status must be one of {sorted(VALID_APP_STATUSES)}")
    _get_published_opportunity_or_404(db, payload.opportunity_id)

    row = db.scalar(
        select(OpportunityApplication).where(
            OpportunityApplication.ngo_user_id == user.id,
            OpportunityApplication.opportunity_id == payload.opportunity_id,
        )
    )
    if row is None:
        row = OpportunityApplication(
            ngo_user_id=user.id,
            opportunity_id=payload.opportunity_id,
            status=payload.status,
            notes=payload.notes,
            submitted_at=utcnow() if payload.status in {"submitted", "applied"} else None,
        )
        db.add(row)
    else:
        row.status = payload.status
        if payload.notes is not None:
            row.notes = payload.notes
        if payload.status in {"submitted", "applied"} and row.submitted_at is None:
            row.submitted_at = utcnow()
    db.commit()
    db.refresh(row)
    return {
        "id": str(row.id),
        "status": row.status,
        "submitted_at": row.submitted_at.isoformat() if row.submitted_at else None,
    }


@router.delete("/applications/{opportunity_id}")
def delete_application(
    opportunity_id: UUID,
    user: NGOUser = Depends(require_verified_ngo),
    db: Session = Depends(get_db),
):
    row = db.scalar(
        select(OpportunityApplication).where(
            OpportunityApplication.ngo_user_id == user.id,
            OpportunityApplication.opportunity_id == opportunity_id,
        )
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Tracked application not found.")
    db.delete(row)
    db.commit()
    return {"status": "removed"}


# --- Notification Centre (Phase 8) ---

@router.get("/notifications", response_model=list[NotificationRead])
def list_notifications(user: NGOUser = Depends(get_current_ngo), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(Notification)
        .where(Notification.recipient_type == "ngo", Notification.recipient_id == user.id)
        .order_by(Notification.delivered_at.desc())
        .limit(50)
    ).all()
    return [NotificationRead.model_validate(r) for r in rows]


@router.post("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: UUID,
    user: NGOUser = Depends(get_current_ngo),
    db: Session = Depends(get_db),
):
    row = db.scalar(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.recipient_type == "ngo",
            Notification.recipient_id == user.id,
        )
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Notification not found.")
    row.is_read = True
    db.commit()
    return {"status": "read"}


# --- Private Registration Documents (12A, 80G, CSR-1, FCRA) ---


@router.get("/documents", response_model=list[NGODocumentRead])
def list_ngo_documents(
    user: NGOUser = Depends(get_current_ngo),
    db: Session = Depends(get_db),
):
    """List the authenticated NGO's own registration documents (unverified allowed for onboarding)."""
    rows = db.scalars(
        select(NGODocument)
        .where(NGODocument.ngo_user_id == user.id)
        .order_by(NGODocument.document_type.asc())
    ).all()
    return [NGODocumentRead.model_validate(r) for r in rows]


@router.post("/documents/{doc_type}", response_model=NGODocumentRead)
async def upload_ngo_document(
    doc_type: str,
    request: Request,
    file: UploadFile = File(...),
    user: NGOUser = Depends(get_current_ngo),
    db: Session = Depends(get_db),
):
    """Upload or replace a private registration certificate with strict validation."""
    check_rate_limit(request, scope=f"ngo_doc_upload:{user.id}", max_requests=5, window_seconds=60)
    normalized_type = doc_type.strip().lower()
    if normalized_type not in VALID_DOC_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Document type must be one of {', '.join(VALID_DOC_TYPES)}.",
        )

    settings = get_settings()
    max_bytes = settings.storage_max_upload_bytes
    # Bounded read prevents buffering arbitrarily large payloads in memory.
    content = await file.read(max_bytes + 1)
    try:
        validated = validate_and_inspect_document(
            filename=file.filename,
            declared_mime=file.content_type,
            content=content,
            max_bytes=max_bytes,
        )
    except DocumentValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        storage = get_storage_backend()
    except StorageNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    new_key = build_object_key(user.id, normalized_type, validated.extension)
    try:
        storage.put_object(new_key, content, validated.content_type)
    except StorageError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    existing = db.scalar(
        select(NGODocument).where(
            NGODocument.ngo_user_id == user.id,
            NGODocument.document_type == normalized_type,
        )
    )
    old_key: str | None = None
    try:
        if existing is None:
            doc = NGODocument(
                ngo_user_id=user.id,
                document_type=normalized_type,
                object_key=new_key,
                original_filename=validated.sanitized_filename,
                content_type=validated.content_type,
                file_size_bytes=validated.file_size_bytes,
                sha256_checksum=validated.sha256_checksum,
                security_scan_status=validated.security_scan_status,
                verification_status="pending",
                verified_by_admin_id=None,
                verified_at=None,
                rejection_reason=None,
            )
            db.add(doc)
        else:
            old_key = existing.object_key
            existing.object_key = new_key
            existing.original_filename = validated.sanitized_filename
            existing.content_type = validated.content_type
            existing.file_size_bytes = validated.file_size_bytes
            existing.sha256_checksum = validated.sha256_checksum
            existing.security_scan_status = validated.security_scan_status
            # Replacement always resets verification and requires fresh admin review.
            existing.verification_status = "pending"
            existing.verified_by_admin_id = None
            existing.verified_at = None
            existing.rejection_reason = None
            doc = existing

        db.commit()
        db.refresh(doc)
    except Exception as exc:
        db.rollback()
        # Best-effort cleanup so a failed DB commit never orphans the new object.
        try:
            storage.delete_object(new_key)
        except StorageError:
            pass
        raise HTTPException(
            status_code=500, detail="Unable to save document metadata."
        ) from exc

    if old_key and old_key != new_key:
        try:
            storage.delete_object(old_key)
        except StorageError:
            pass

    return NGODocumentRead.model_validate(doc)


@router.get("/documents/{doc_type}/download-url")
def get_ngo_document_download_url(
    doc_type: str,
    user: NGOUser = Depends(get_current_ngo),
    db: Session = Depends(get_db),
):
    """Return a short-lived private download URL for the authenticated NGO's own document."""
    normalized_type = doc_type.strip().lower()
    doc = db.scalar(
        select(NGODocument).where(
            NGODocument.ngo_user_id == user.id,
            NGODocument.document_type == normalized_type,
        )
    )
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found.")

    settings = get_settings()
    try:
        storage = get_storage_backend()
        url = storage.generate_download_url(
            doc.object_key,
            filename=doc.original_filename,
            content_type=doc.content_type,
            expires_in=settings.storage_presign_ttl_seconds,
        )
    except (StorageNotConfiguredError, StorageError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    return {
        "download_url": url,
        "expires_in_seconds": settings.storage_presign_ttl_seconds,
        "filename": doc.original_filename,
        "content_type": doc.content_type,
    }


@router.delete("/documents/{doc_type}")
def delete_ngo_document(
    doc_type: str,
    user: NGOUser = Depends(get_current_ngo),
    db: Session = Depends(get_db),
):
    """Securely delete the authenticated NGO's own document from storage and database."""
    normalized_type = doc_type.strip().lower()
    doc = db.scalar(
        select(NGODocument).where(
            NGODocument.ngo_user_id == user.id,
            NGODocument.document_type == normalized_type,
        )
    )
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found.")

    try:
        storage = get_storage_backend()
        storage.delete_object(doc.object_key)
    except (StorageNotConfiguredError, StorageError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    db.delete(doc)
    db.commit()
    return {"status": "deleted", "document_type": normalized_type}
