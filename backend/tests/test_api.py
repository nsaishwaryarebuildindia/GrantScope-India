"""Tests for Stage 1 FastAPI REST API endpoints."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.seed import seed_taxonomy


def test_root_and_v1_health_endpoints(client: TestClient) -> None:
    for path in ("/health", "/api/v1/health"):
        response = client.get(path)
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "ok"
        assert body["database_connected"] is True
        assert body["gemini_configured"] is False
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"


def test_stats_return_real_zeros_when_empty(client: TestClient) -> None:
    response = client.get("/api/v1/stats")
    assert response.status_code == 200
    assert response.json() == {
        "total_published_opportunities": 0,
        "open_opportunities": 0,
        "funding_organisations": 0,
        "opportunities_added_recently": 0,
    }


def test_categories_and_sectors_endpoints(client: TestClient, db_session: Session) -> None:
    seed_taxonomy(db_session)

    cats = client.get("/api/v1/categories")
    assert cats.status_code == 200
    assert len(cats.json()) == 10
    assert cats.json()[0]["slug"] == "csr-funding"
    assert cats.json()[0]["opportunity_count"] == 0

    single = client.get("/api/v1/categories/coffee-board")
    assert single.status_code == 200
    assert single.json()["name"] == "Coffee Board"

    missing = client.get("/api/v1/categories/does-not-exist")
    assert missing.status_code == 404

    sectors = client.get("/api/v1/sectors")
    assert sectors.status_code == 200
    assert len(sectors.json()) > 0


def test_opportunities_endpoints_empty_state(client: TestClient) -> None:
    listing = client.get("/api/v1/opportunities")
    assert listing.status_code == 200
    assert listing.json() == {
        "items": [],
        "total": 0,
        "page": 1,
        "page_size": 12,
        "total_pages": 0,
    }

    assert client.get("/api/v1/opportunities/featured").json() == []
    assert client.get("/api/v1/opportunities/closing-soon").json() == []
    assert client.get("/api/v1/opportunities/non-existent-slug").status_code == 404


def test_newsletter_subscribe_and_idempotency(client: TestClient) -> None:
    payload = {
        "email": "alerts@example.org",
        "organisation_name": "Example Trust",
        "preferred_categories": ["csr-funding", "women-empowerment"],
    }
    first = client.post("/api/v1/newsletter/subscribe", json=payload)
    assert first.status_code == 201
    assert first.json()["email"] == "alerts@example.org"
    assert first.json()["is_active"] is True

    second = client.post("/api/v1/newsletter/subscribe", json=payload)
    assert second.status_code == 201
    assert second.json()["id"] == first.json()["id"]

    invalid = client.post("/api/v1/newsletter/subscribe", json={"email": "not-an-email"})
    assert invalid.status_code == 422


def test_admin_overview_requires_authentication(client: TestClient) -> None:
    response = client.get("/api/v1/admin/overview")
    assert response.status_code == 401
