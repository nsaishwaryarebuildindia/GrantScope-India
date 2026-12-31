"""FastAPI application entrypoint for the CSR & Grant Opportunity Intelligence Platform."""

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app.api.v1.router import api_router
from app.automation.scheduler import scheduler
from app.core.config import get_settings
from app.core.database import check_database_connection, get_db
from app.core.exceptions import register_exception_handlers
from app.schemas.common import HealthResponse


@asynccontextmanager
async def lifespan(_app: FastAPI):
    scheduler.start()
    yield
    scheduler.stop()


def create_app() -> FastAPI:
    """Application factory enabling clean test isolation."""
    settings = get_settings()

    application = FastAPI(
        title=f"{settings.site_name} API",
        description=(
            "REST API for discovering, verifying, and publishing CSR funding, NGO grants, "
            "government schemes, tenders, RFPs, and development opportunities in India."
        ),
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    @application.middleware("http")
    async def add_security_headers(request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    register_exception_handlers(application)

    @application.get("/health", response_model=HealthResponse, tags=["System"])
    def root_health_check(db: Session = Depends(get_db)) -> HealthResponse:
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

    application.include_router(api_router, prefix=settings.api_v1_prefix)
    return application


app = create_app()
