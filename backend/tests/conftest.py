"""Pytest fixtures providing an isolated in-memory SQLite database and TestClient."""

import os

# Ensure tests never attempt to connect to an unconfigured PostgreSQL host on import.
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
# Ephemeral test-only signing key (never used in production).
os.environ.setdefault("SECRET_KEY", "pytest-ephemeral-signing-key-not-for-production-use")
# Prevent unit tests from calling live billable Gemini, Resend, or Redis Cloud services when backend/.env has real keys.
os.environ["AI_PROVIDER"] = "mock"
os.environ["GEMINI_API_KEY"] = ""
os.environ["RESEND_API_KEY"] = ""
os.environ["RATE_LIMIT_BACKEND"] = "memory"
os.environ["REDIS_URL"] = ""
os.environ["STORAGE_BACKEND"] = "memory"

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.database import Base, get_db
from app.core.rate_limit import reset_rate_limits
from app.main import create_app


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """Create all 11 tables in an isolated in-memory SQLite database per test."""
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=test_engine)
    TestingSessionLocal = sessionmaker(bind=test_engine, autocommit=False, autoflush=False)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """FastAPI TestClient wired to the isolated test database session."""
    reset_rate_limits()
    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
