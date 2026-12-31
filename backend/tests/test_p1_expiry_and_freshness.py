"""P1 tests: automated expiry sweep, scheduler safety, public portal exclusion, and HTML cleaning."""

from datetime import date, datetime, timedelta, timezone
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.automation.deadline import sweep_expired_opportunities
from app.automation.extractors import extract_html_document
from app.automation.freshness import india_today
from app.automation.scheduler import (
    SourceScheduler,
    run_expiry_sweep_safe,
    run_scheduler_cycle,
)
from app.core.security import hash_password
from app.models.automation import AdminUser, AutomationLog
from app.models.enums import AdminApprovalStatus, AdminRole, OpportunityStatus
from app.models.opportunity import Opportunity


def _make_opp(
    db: Session,
    *,
    slug: str,
    title: str,
    status: str = OpportunityStatus.PUBLISHED.value,
    approval: str = AdminApprovalStatus.APPROVED.value,
    deadline: date | None = None,
    is_featured: bool = False,
) -> Opportunity:
    opp = Opportunity(
        slug=slug,
        title=title,
        short_description=f"Summary for {title}",
        status=status,
        admin_approval_status=approval,
        application_deadline=deadline,
        is_featured=is_featured,
        published_at=datetime.now(timezone.utc) if status == OpportunityStatus.PUBLISHED.value else None,
        original_source_url=f"https://official.example.gov.in/{slug}",
    )
    db.add(opp)
    db.commit()
    db.refresh(opp)
    return opp


def test_expiry_sweep_transitions_only_published_expired(db_session: Session) -> None:
    today = india_today()
    past = today - timedelta(days=5)
    future = today + timedelta(days=30)

    exp_pub = _make_opp(
        db_session,
        slug="pub-expired",
        title="Published Past Deadline",
        status=OpportunityStatus.PUBLISHED.value,
        deadline=past,
    )
    fut_pub = _make_opp(
        db_session,
        slug="pub-future",
        title="Published Future Deadline",
        status=OpportunityStatus.PUBLISHED.value,
        deadline=future,
    )
    no_date_pub = _make_opp(
        db_session,
        slug="pub-missing-date",
        title="Published Missing Deadline",
        status=OpportunityStatus.PUBLISHED.value,
        deadline=None,
    )
    pending_exp = _make_opp(
        db_session,
        slug="pending-expired",
        title="Pending Past Deadline",
        status=OpportunityStatus.NEEDS_VERIFICATION.value,
        approval=AdminApprovalStatus.PENDING.value,
        deadline=past,
    )

    result = sweep_expired_opportunities(db_session, reference_date=today)
    assert result["expired_count"] == 1
    assert result["expired_opportunity_ids"] == [str(exp_pub.id)]

    db_session.refresh(exp_pub)
    db_session.refresh(fut_pub)
    db_session.refresh(no_date_pub)
    db_session.refresh(pending_exp)

    assert exp_pub.status == OpportunityStatus.EXPIRED.value
    assert fut_pub.status == OpportunityStatus.PUBLISHED.value
    assert no_date_pub.status == OpportunityStatus.PUBLISHED.value
    # Pending records must NEVER be auto-rejected or auto-expired.
    assert pending_exp.status == OpportunityStatus.NEEDS_VERIFICATION.value
    assert pending_exp.admin_approval_status == AdminApprovalStatus.PENDING.value

    # Audit log entry created for the transition.
    logs = db_session.scalars(
        select(AutomationLog).where(
            AutomationLog.module_name == "deadline_expiry_sweep",
            AutomationLog.event_type == "opportunity_expired",
        )
    ).all()
    assert len(logs) == 1
    assert logs[0].opportunity_id == exp_pub.id
    assert logs[0].details["previous_status"] == "published"
    assert logs[0].details["new_status"] == "expired"
    assert logs[0].details["application_deadline"] == past.isoformat()
    assert logs[0].details["reference_date"] == today.isoformat()

    # Repeated sweep is strictly idempotent.
    second = sweep_expired_opportunities(db_session, reference_date=today)
    assert second["expired_count"] == 0
    assert second["expired_opportunity_ids"] == []
    logs_after = db_session.scalars(
        select(AutomationLog).where(
            AutomationLog.module_name == "deadline_expiry_sweep",
            AutomationLog.event_type == "opportunity_expired",
        )
    ).all()
    assert len(logs_after) == 1


def test_public_portal_excludes_expired_and_keeps_unknown_deadlines(
    client: TestClient, db_session: Session
) -> None:
    today = india_today()
    past = today - timedelta(days=3)
    soon = today + timedelta(days=10)

    _make_opp(
        db_session,
        slug="featured-past-published",
        title="Stale Featured Published",
        status=OpportunityStatus.PUBLISHED.value,
        deadline=past,
        is_featured=True,
    )
    _make_opp(
        db_session,
        slug="featured-already-expired",
        title="Swept Expired Featured",
        status=OpportunityStatus.EXPIRED.value,
        deadline=past,
        is_featured=True,
    )
    active = _make_opp(
        db_session,
        slug="featured-active",
        title="Active Featured Grant",
        status=OpportunityStatus.PUBLISHED.value,
        deadline=soon,
        is_featured=True,
    )
    unknown = _make_opp(
        db_session,
        slug="featured-unknown-deadline",
        title="Ongoing No Deadline Grant",
        status=OpportunityStatus.PUBLISHED.value,
        deadline=None,
        is_featured=True,
    )

    # Homepage stats exclude expired.
    stats = client.get("/api/v1/stats")
    assert stats.status_code == 200
    assert stats.json()["total_published_opportunities"] == 2
    assert stats.json()["open_opportunities"] == 2

    # Featured listing excludes expired and includes future + unknown deadlines.
    featured = client.get("/api/v1/opportunities/featured")
    assert featured.status_code == 200
    featured_slugs = {item["slug"] for item in featured.json()}
    assert featured_slugs == {active.slug, unknown.slug}

    # Default listing excludes expired and includes future + unknown deadlines.
    default_list = client.get("/api/v1/opportunities")
    assert default_list.status_code == 200
    default_slugs = {item["slug"] for item in default_list.json()["items"]}
    assert default_slugs == {active.slug, unknown.slug}

    # Explicit expired filter returns both swept expired and past-deadline published.
    expired_list = client.get("/api/v1/opportunities?status=expired")
    assert expired_list.status_code == 200
    expired_slugs = {item["slug"] for item in expired_list.json()["items"]}
    assert expired_slugs == {"featured-past-published", "featured-already-expired"}

    # Closing soon only returns active upcoming deadlines.
    closing = client.get("/api/v1/opportunities/closing-soon")
    assert closing.status_code == 200
    assert [item["slug"] for item in closing.json()] == [active.slug]

    # Pending/unverified opportunity is never exposed on public detail endpoint.
    _make_opp(
        db_session,
        slug="unverified-draft-hidden",
        title="Unverified Historical Call",
        status=OpportunityStatus.NEEDS_VERIFICATION.value,
        approval=AdminApprovalStatus.PENDING.value,
        deadline=None,
    )
    assert client.get("/api/v1/opportunities/unverified-draft-hidden").status_code == 404


def test_admin_retains_explicit_access_to_expired_records(
    client: TestClient, db_session: Session
) -> None:
    today = india_today()
    _make_opp(
        db_session,
        slug="admin-expired-item",
        title="Expired Grant Record",
        status=OpportunityStatus.EXPIRED.value,
        deadline=today - timedelta(days=10),
    )

    admin = AdminUser(
        email="p1admin@example.org",
        full_name="P1 Admin",
        hashed_password=hash_password("StrongP1Pass!123"),
        role=AdminRole.SUPER_ADMIN.value,
        is_active=True,
    )
    db_session.add(admin)
    db_session.commit()

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "p1admin@example.org", "password": "StrongP1Pass!123"},
    )
    assert login.status_code == 200

    res = client.get("/api/v1/admin/opportunities?status=expired")
    assert res.status_code == 200
    slugs = [item["slug"] for item in res.json()["items"]]
    assert "admin-expired-item" in slugs


def test_html_cleaning_strips_chrome_and_preserves_announcement_and_pdfs() -> None:
    html = """
    <html>
      <head>
        <title>Call for Proposals 2027 - Sample Ministry</title>
        <style>.hidden { display: none; }</style>
        <script>console.log("tracking noise");</script>
      </head>
      <body>
        <header>
          <p>GOVERNMENT SITE BANNER SKIP TO MAIN CONTENT</p>
        </header>
        <nav>
          <a href="/home">Home</a>
          <a href="/about">About Us</a>
        </nav>
        <aside>
          <p>IRRELEVANT SIDEBAR ADVERTISEMENT</p>
        </aside>
        <main>
          <article>
            <header>
              <h1>Call for Proposals for Climate Adaptation 2027</h1>
              <time>15 January 2027</time>
            </header>
            <p>Non-profit organisations registered under 12A and CSR-1 may apply before 31 March 2027.</p>
            <a href="/uploads/2027/cfp-climate-grant.pdf">Download Official Guidelines PDF</a>
          </article>
        </main>
        <footer>
          <p>FOOTER COPYRIGHT NOTICE 2027</p>
          <a href="/uploads/cyber_security_policy.pdf">Cyber Security Policy</a>
        </footer>
      </body>
    </html>
    """
    doc = extract_html_document("https://example.gov.in/announcements/cfp-2027", html)

    # Chrome / boilerplate removed
    assert "GOVERNMENT SITE BANNER" not in doc.text
    assert "SKIP TO MAIN CONTENT" not in doc.text
    assert "IRRELEVANT SIDEBAR ADVERTISEMENT" not in doc.text
    assert "FOOTER COPYRIGHT NOTICE" not in doc.text
    assert "tracking noise" not in doc.text
    assert ".hidden" not in doc.text

    # Meaningful content and announcement PDF preserved
    assert "Call for Proposals for Climate Adaptation 2027" in doc.text
    assert "15 January 2027" in doc.text
    assert "31 March 2027" in doc.text
    assert "https://example.gov.in/uploads/2027/cfp-climate-grant.pdf" in doc.metadata["pdf_links"]
    assert "https://example.gov.in/uploads/cyber_security_policy.pdf" not in doc.metadata["pdf_links"]


def test_html_cleaning_preserves_aspnet_form_wrapped_content() -> None:
    html = """
    <html><head><title>Coffee Board Tenders</title></head>
    <body>
      <form id="form1" runat="server">
        <nav><a href="/home">Home</a></nav>
        <div>
          <h1>Active Tenders & Notices 2027</h1>
          <p>Tender for subsidy evaluation study. Last Date: 31 January 2027.</p>
          <a href="/tenders/eval-2027.pdf">Download Tender Notice PDF</a>
        </div>
        <footer>Copyright 2027</footer>
      </form>
    </body></html>
    """
    doc = extract_html_document("https://coffeeboard.gov.in/Tenders.aspx", html)
    assert "Active Tenders & Notices 2027" in doc.text
    assert "31 January 2027" in doc.text
    assert "https://coffeeboard.gov.in/tenders/eval-2027.pdf" in doc.metadata["pdf_links"]
    assert "Copyright 2027" not in doc.text


def test_scheduler_disabled_does_not_start() -> None:
    sched = SourceScheduler()
    with patch("app.automation.scheduler.get_settings") as mock_settings:
        mock_settings.return_value.scheduler_enabled = False
        mock_settings.return_value.scheduler_interval_seconds = 60
        sched.start()
        assert sched.is_running is False
        status = sched.status()
        assert status["enabled"] is False
        assert status["running"] is False


def test_scheduler_expiry_sweep_error_is_contained(db_session: Session) -> None:
    with patch(
        "app.automation.scheduler.sweep_expired_opportunities",
        side_effect=RuntimeError("simulated DB failure"),
    ):
        res = run_expiry_sweep_safe(db_session)
        assert res["expired_count"] == 0
        assert res["error"] == "RuntimeError"

    # Full cycle continues to run due source checks even when expiry sweep fails.
    with (
        patch(
            "app.automation.scheduler.sweep_expired_opportunities",
            side_effect=RuntimeError("simulated sweep crash"),
        ),
        patch(
            "app.automation.scheduler.run_due_sources_once",
            return_value={
                "checked_count": 0,
                "checked_source_ids": [],
                "skipped_locked_count": 0,
                "not_due_count": 0,
            },
        ) as mock_due,
    ):
        summary = run_scheduler_cycle(db_session)
        assert mock_due.called
        assert summary["expiry_sweep"]["error"] == "RuntimeError"
        assert summary["checked_count"] == 0
