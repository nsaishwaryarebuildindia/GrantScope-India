"""Tests for contact form submissions, spam honeypot, rate limiting, opportunity_type filter, sorting, and card attribution."""

from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.rate_limit import reset_rate_limits
from app.core.security import hash_password
from app.models.automation import AdminUser
from app.models.enums import AdminRole, AdminApprovalStatus, OpportunityStatus
from app.models.opportunity import Opportunity


def test_contact_form_validation_honeypot_rate_limit_and_admin_inbox(
    client: TestClient, db_session: Session
) -> None:
    reset_rate_limits()

    # Honeypot spam trap rejected.
    spam = client.post(
        "/api/v1/contact",
        json={
            "name": "Bot",
            "email": "bot@example.org",
            "subject": "Spam subject",
            "message": "Buy something spammy right now!",
            "website": "http://spam.example.com",
        },
    )
    assert spam.status_code == 400

    # Valid submissions succeed up to rate limit (5/min).
    for i in range(5):
        res = client.post(
            "/api/v1/contact",
            json={
                "name": f"Visitor {i}",
                "email": f"visitor{i}@example.org",
                "subject": f"Source Suggestion {i}",
                "message": "Please track this official CSR announcement page.",
            },
        )
        assert res.status_code == 201
    contact_id = res.json()["id"]

    # 6th request within window is rate limited.
    limited = client.post(
        "/api/v1/contact",
        json={
            "name": "Visitor 6",
            "email": "visitor6@example.org",
            "subject": "Too fast",
            "message": "Testing rate limit enforcement on contact form.",
        },
    )
    assert limited.status_code == 429

    # Unauthenticated admin inbox rejected.
    assert client.get("/api/v1/admin/contacts").status_code == 401

    # Authenticated editor can view and update contact submission.
    db_session.add(
        AdminUser(
            email="contactadmin@example.org",
            full_name="Contact Admin",
            hashed_password=hash_password("StrongContactPass!123"),
            role=AdminRole.EDITOR.value,
            is_active=True,
        )
    )
    db_session.commit()
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "contactadmin@example.org", "password": "StrongContactPass!123"},
        ).status_code
        == 200
    )

    inbox = client.get("/api/v1/admin/contacts")
    assert inbox.status_code == 200
    assert len(inbox.json()) == 5

    updated = client.patch(
        f"/api/v1/admin/contacts/{contact_id}",
        json={"status": "reviewed"},
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "reviewed"
    reset_rate_limits()


def test_opportunity_type_filter_sorting_and_card_attribution(
    client: TestClient, db_session: Session
) -> None:
    o1 = Opportunity(
        slug="test-csr-small",
        title="Rural School Grant",
        short_description="CSR funding for schools.",
        opportunity_type="csr_funding",
        funding_amount_max=Decimal("500000"),
        eligible_applicants="12A & CSR-1 NGOs",
        original_source_url="https://official.example.org/csr-small",
        status=OpportunityStatus.PUBLISHED.value,
        admin_approval_status=AdminApprovalStatus.APPROVED.value,
    )
    o2 = Opportunity(
        slug="test-govt-large",
        title="National Climate Scheme",
        short_description="Government grant for climate resilience.",
        opportunity_type="government_grant",
        funding_amount_max=Decimal("5000000"),
        original_source_url="https://scheme.gov.in/climate",
        status=OpportunityStatus.PUBLISHED.value,
        admin_approval_status=AdminApprovalStatus.APPROVED.value,
    )
    db_session.add_all([o1, o2])
    db_session.commit()

    # Filter by opportunity_type
    csr_only = client.get("/api/v1/opportunities?opportunity_type=csr_funding")
    assert csr_only.status_code == 200
    assert csr_only.json()["total"] == 1
    item = csr_only.json()["items"][0]
    assert item["original_source_url"] == "https://official.example.org/csr-small"
    assert item["eligible_applicants"] == "12A & CSR-1 NGOs"

    # Sort by funding_amount DESC
    by_amt = client.get("/api/v1/opportunities?sort=funding_amount")
    assert by_amt.status_code == 200
    assert by_amt.json()["items"][0]["slug"] == "test-govt-large"

    # Sort by relevance with query
    by_rel = client.get("/api/v1/opportunities?q=Climate&sort=relevance")
    assert by_rel.status_code == 200
    assert by_rel.json()["items"][0]["slug"] == "test-govt-large"
