"""Admin authentication routes: login, logout, and current session inspection."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin
from app.core.config import get_settings
from app.core.database import get_db, utcnow
from app.core.rate_limit import check_rate_limit
from app.core.security import (
    ADMIN_COOKIE_NAME,
    create_access_token,
    verify_password,
)
from app.models.automation import AdminUser
from app.schemas.admin import AdminLoginRequest, AdminLoginResponse, AdminUserRead
from app.services.audit_service import log_admin_action

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/login", response_model=AdminLoginResponse)
def login(
    payload: AdminLoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AdminLoginResponse:
    check_rate_limit(request, scope="admin_login", max_requests=10, window_seconds=60)
    settings = get_settings()
    email = str(payload.email).strip().lower()
    user = db.scalar(select(AdminUser).where(AdminUser.email == email))

    if user is None or not user.is_active or not verify_password(payload.password, user.hashed_password):
        log_admin_action(
            db,
            event_type="admin_login_failed",
            message=f"Failed login attempt for {email}.",
            level="WARNING",
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    try:
        token, expires_in = create_access_token(user.id, user.role)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    user.last_login_at = utcnow()
    log_admin_action(
        db,
        event_type="admin_login",
        message=f"Admin user {user.email} logged in.",
        admin_id=user.id,
    )
    db.commit()
    db.refresh(user)

    response.set_cookie(
        key=ADMIN_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=settings.environment.lower() == "production",
        max_age=expires_in,
        path="/",
    )

    return AdminLoginResponse(
        user=AdminUserRead.model_validate(user),
        expires_in=expires_in,
    )


@router.post("/logout")
def logout(
    response: Response,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(get_current_admin),
) -> dict[str, str]:
    log_admin_action(
        db,
        event_type="admin_logout",
        message=f"Admin user {current_admin.email} logged out.",
        admin_id=current_admin.id,
    )
    db.commit()
    response.delete_cookie(key=ADMIN_COOKIE_NAME, path="/")
    return {"message": "Logged out successfully."}


@router.get("/me", response_model=AdminUserRead)
def me(current_admin: AdminUser = Depends(get_current_admin)) -> AdminUserRead:
    return AdminUserRead.model_validate(current_admin)
