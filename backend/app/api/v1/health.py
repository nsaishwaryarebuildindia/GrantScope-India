"""Health and live statistics endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import check_database_connection, get_db
from app.schemas.common import HealthResponse, PlatformStats
from app.services.opportunity_service import get_platform_stats

router = APIRouter(tags=["System"])


@router.get("/health", response_model=HealthResponse)
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    settings = get_settings()
    db_ok, db_error = check_database_connection(db)
    return HealthResponse(
        status="ok" if db_ok else "degraded",
        service=f"{settings.site_name} API",
        environment=settings.environment,
        database_connected=db_ok,
        database_error=db_error,
        ai_provider=settings.ai_provider,
        gemini_configured=settings.gemini_configured,
    )


@router.get("/stats", response_model=PlatformStats)
def platform_stats(db: Session = Depends(get_db)) -> PlatformStats:
    return get_platform_stats(db)
