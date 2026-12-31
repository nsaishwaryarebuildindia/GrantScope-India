"""End-to-end mocked integration tests connecting discover_source_announcements() to run_source_check()."""

from unittest.mock import MagicMock, patch

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.automation.runner import run_source_check
from app.models.enums import AdminApprovalStatus, OpportunityStatus, SourceCheckStatus
from app.models.opportunity import Opportunity
from app.models.source import SourceRegistry


def _fake_response(url: str, html: str, *, status_code: int = 200, content_type: str = "text/html") -> httpx.Response:
    resp = MagicMock(spec=httpx.Response)
    resp.status_code = status_code
    resp.headers = {"content-type": content_type}
    resp.text = html
    resp.content = html.encode("utf-8")
    resp.url = url
    resp.raise_for_status = MagicMock()
    return resp


def test_tata_trusts_listing_discovers_fetches_stages_and_skips_unchanged(
    db_session: Session,
) -> None:
    src = SourceRegistry(
        source_name="Tata Trusts — Opportunities for Grantees",
        source_url="https://www.tatatrusts.org/join-us/opportunities-for-grantees",
        source_type="foundation",
        monitoring_method="http_html",
        monitoring_frequency_minutes=720,
        is_active=True,
        respects_robots_txt=True,
        monitoring_config={
            "page_type": "funding_announcements",
            "is_opportunity_feed": True,
            "approved_domains": ["tatatrusts.org", "www.tatatrusts.org"],
        },
    )
    db_session.add(src)
    db_session.commit()
    db_session.refresh(src)

    listing_html = """
    <html><head><title>Opportunities for Grantees</title></head>
    <body>
      <header><a href="/explore/individual-grants">Individual Grants</a></header>
      <main>
        <p>Current funding announcements for Indian NGOs.</p>
        <a href="/calls/rural-health-grant-2027">Call for Proposal: Rural Health Grant 2027</a>
      </main>
    </body></html>
    """
    child_html = """
    <html><head><title>Rural Health Grant 2027</title></head>
    <body><main>
      <h1>Rural Health Grant 2027</h1>
      <p>Grant funding up to Rs. 50 lakh for registered Indian NGOs working in rural healthcare. Deadline: 30 June 2027.</p>
      <a href="https://www.tatatrusts.org/apply/rural-health-2027">Apply Now</a>
    </main></body></html>
    """

    def _fake_fetch(_client, url, **_kwargs):
        if "rural-health-grant-2027" in url:
            return _fake_response(url, child_html), url
        return _fake_response(url, listing_html), url

    mock_ai = MagicMock()
    mock_ai.provider_name = "mock"
    mock_ai._model = "mock"
    mock_ai.analyze_opportunity.side_effect = [
        {
            "is_funding_opportunity": True,
            "confidence": 0.92,
            "opportunity_type": "foundation_grant",
            "category_slug": "ngo-foundation-grants",
            "sector_slug": "healthcare-nutrition",
            "funding_amount_text": "up to Rs. 50 lakh",
            "official_application_url": "https://www.tatatrusts.org/apply/rural-health-2027",
            "application_deadline_raw": "30 June 2027",
            "financial_year": "FY 2027-28",
            "eligible_applicants": "Registered Indian NGOs",
            "short_description": "Rural healthcare grant for NGOs.",
            "needs_verification_fields": [],
            "verification_flags": [],
        },
        {
            "is_funding_opportunity": False,
            "confidence": 0.2,
            "opportunity_type": "other",
            "needs_verification_fields": [],
            "verification_flags": [],
        },
    ]

    with (
        patch("app.automation.runner.fetch_url_with_safe_redirects", side_effect=_fake_fetch) as mock_fetch,
        patch("app.automation.runner.validate_safe_url", side_effect=lambda u, **_kw: u),
        patch("app.automation.runner.get_ai_provider", return_value=mock_ai),
    ):
        check1 = run_source_check(db_session, src)

    assert check1.status == SourceCheckStatus.SUCCESS.value
    assert check1.items_discovered == 2  # 1 listing + 1 discovered child
    assert check1.items_new == 1
    assert check1.check_metadata["discovery_status"] == "discovered"
    # Header nav link was NOT fetched
    fetched_urls = [c.args[1] for c in mock_fetch.call_args_list]
    assert "https://www.tatatrusts.org/calls/rural-health-grant-2027" in fetched_urls
    assert all("individual-grants" not in u for u in fetched_urls)

    opps = db_session.scalars(select(Opportunity)).all()
    assert len(opps) == 1
    assert opps[0].source_id == src.id
    assert opps[0].original_source_url == "https://www.tatatrusts.org/calls/rural-health-grant-2027"
    assert opps[0].official_application_url == "https://www.tatatrusts.org/apply/rural-health-2027"
    assert opps[0].funding_amount_max == 5000000
    assert opps[0].status == OpportunityStatus.NEEDS_VERIFICATION.value
    assert opps[0].admin_approval_status == AdminApprovalStatus.PENDING.value

    # Second run sees unchanged listing hash and skips child fetches & AI completely
    db_session.refresh(src)
    assert "last_page_hash" in src.monitoring_config
    with (
        patch("app.automation.runner.fetch_url_with_safe_redirects", side_effect=_fake_fetch) as mock_fetch2,
        patch("app.automation.runner.validate_safe_url", side_effect=lambda u, **_kw: u),
        patch("app.automation.runner.get_ai_provider", return_value=mock_ai) as mock_get_ai,
    ):
        check2 = run_source_check(db_session, src)

    assert check2.status == SourceCheckStatus.SUCCESS.value
    assert check2.check_metadata["discovery_status"] == "unchanged"
    assert check2.items_new == 0
    assert mock_fetch2.call_count == 1  # Listing page only
    mock_get_ai.assert_not_called()


def test_coffee_board_tenders_preserves_text_without_postbacks(db_session: Session) -> None:
    src = SourceRegistry(
        source_name="Coffee Board of India — Tenders",
        source_url="https://coffeeboard.gov.in/Tenders.aspx",
        source_type="govt_website",
        monitoring_method="http_html",
        monitoring_frequency_minutes=720,
        is_active=True,
        monitoring_config={
            "page_type": "tenders_listing",
            "is_opportunity_feed": True,
            "approved_domains": ["coffeeboard.gov.in", "www.coffeeboard.gov.in"],
        },
    )
    db_session.add(src)
    db_session.commit()
    db_session.refresh(src)

    html = """
    <html><head><title>Tenders / Notifications</title></head>
    <body><form id="form1"><table>
      <tr><th>Date</th><th>Subject</th><th>File</th></tr>
      <tr>
        <td><span>15/12/2026</span></td>
        <td><span>Supply and Commissioning of Solar Polyhouse Dryer Reg</span></td>
        <td><input type="image" name="GridView1$ctl02$ImageButton1" src="" /></td>
      </tr>
    </table></form></body></html>
    """
    mock_ai = MagicMock()
    mock_ai.provider_name = "mock"
    mock_ai._model = "mock"
    mock_ai.analyze_opportunity.return_value = {
        "is_funding_opportunity": True,
        "confidence": 0.8,
        "opportunity_type": "tender",
        "category_slug": "coffee-board",
        "short_description": "Solar Polyhouse Dryer tender dated 15/12/2026.",
        "announcement_date_raw": "15/12/2026",
        "needs_verification_fields": ["application_deadline"],
        "verification_flags": [],
    }

    with (
        patch(
            "app.automation.runner.fetch_url_with_safe_redirects",
            return_value=(_fake_response(src.source_url, html), src.source_url),
        ),
        patch("app.automation.runner.validate_safe_url", return_value=src.source_url),
        patch("app.automation.runner.get_ai_provider", return_value=mock_ai),
    ):
        check = run_source_check(db_session, src)

    assert check.status == SourceCheckStatus.SUCCESS.value
    assert check.items_new == 1
    opp = db_session.scalar(select(Opportunity))
    assert opp is not None
    assert "Solar Polyhouse Dryer" in (opp.description or "")
    assert opp.status == OpportunityStatus.NEEDS_VERIFICATION.value


def test_moefcc_scheme_pdf_and_wipro_fellowship_integration(db_session: Session) -> None:
    moef = SourceRegistry(
        source_name="MoEFCC — Schemes & Programmes",
        source_url="https://moef.gov.in/schemes-and-programmes",
        source_type="ministry",
        monitoring_method="http_html",
        monitoring_frequency_minutes=1440,
        is_active=True,
        monitoring_config={
            "page_type": "schemes_listing",
            "is_opportunity_feed": True,
            "approved_domains": ["moef.gov.in"],
        },
    )
    wipro = SourceRegistry(
        source_name="Wipro Foundation — Education Fellowship 2027-28",
        source_url="https://www.wiprofoundation.org/education_programs/wipro-education-fellowship-program/",
        source_type="foundation",
        monitoring_method="http_html",
        monitoring_frequency_minutes=720,
        is_active=True,
        monitoring_config={
            "page_type": "fellowship_announcement",
            "is_opportunity_feed": True,
            "approved_domains": ["wiprofoundation.org", "www.wiprofoundation.org"],
        },
    )
    db_session.add_all([moef, wipro])
    db_session.commit()

    moef_html = """
    <html><head><title>MoEFCC Schemes</title></head><body><main>
      <p>National environmental schemes and guidelines for eligible institutions.</p>
      <a href="/uploads/2017/06/Implementation-Guidlines-Nager-Van-Yojana.pdf">Guidelines</a>
    </main></body></html>
    """
    wipro_html = """
    <html><head><title>Wipro Foundation Education Fellowship - Call For Applications 2027-28</title></head>
    <body><main>
      <p>Fellowship grant of Rs. 20 lakh per year for FY 2027-28 for Indian education nonprofits.</p>
      <a href="https://www.wiprofoundation.org/wipro-foundation-education-fellowship-call-for-applications-2027-28/">Apply Now</a>
    </main></body></html>
    """

    mock_ai = MagicMock()
    mock_ai.provider_name = "mock"
    mock_ai._model = "mock"
    mock_ai.analyze_opportunity.side_effect = [
        {
            "is_funding_opportunity": True,
            "confidence": 0.75,
            "opportunity_type": "government_grant",
            "category_slug": "environment-sustainability",
            "application_deadline_raw": "31 July 2016",
            "short_description": "Historical MoEFCC scheme call.",
            "needs_verification_fields": [],
            "verification_flags": [],
        },
        {
            "is_funding_opportunity": True,
            "confidence": 0.95,
            "opportunity_type": "fellowship",
            "category_slug": "skill-development-education",
            "funding_amount_text": "Rs. 20 lakh per year",
            "financial_year": "FY 2027-28",
            "official_application_url": "https://www.wiprofoundation.org/wipro-foundation-education-fellowship-call-for-applications-2027-28/",
            "eligible_applicants": "Indian education nonprofits",
            "short_description": "Wipro Education Fellowship 2027-28.",
            "needs_verification_fields": ["application_deadline"],
            "verification_flags": [],
        },
    ]

    with (
        patch(
            "app.automation.runner.fetch_url_with_safe_redirects",
            return_value=(_fake_response(moef.source_url, moef_html), moef.source_url),
        ),
        patch("app.automation.runner.validate_safe_url", side_effect=lambda u, **_kw: u),
        patch("app.automation.runner._fetch_linked_pdfs", return_value=[]),
        patch("app.automation.runner.get_ai_provider", return_value=mock_ai),
    ):
        c_moef = run_source_check(db_session, moef)
    assert c_moef.status == SourceCheckStatus.SUCCESS.value
    assert c_moef.items_new == 1

    with (
        patch(
            "app.automation.runner.fetch_url_with_safe_redirects",
            return_value=(_fake_response(wipro.source_url, wipro_html), wipro.source_url),
        ),
        patch("app.automation.runner.validate_safe_url", side_effect=lambda u, **_kw: u),
        patch("app.automation.runner.get_ai_provider", return_value=mock_ai),
    ):
        c_wipro = run_source_check(db_session, wipro)
    assert c_wipro.status == SourceCheckStatus.SUCCESS.value
    assert c_wipro.items_new == 1

    opps = {o.source_id: o for o in db_session.scalars(select(Opportunity)).all()}
    moef_opp = opps[moef.id]
    wipro_opp = opps[wipro.id]
    assert moef_opp.raw_extracted_payload["freshness_status"] == "expired"
    assert moef_opp.status == OpportunityStatus.NEEDS_VERIFICATION.value
    assert wipro_opp.opportunity_type == "fellowship"
    assert wipro_opp.funding_amount_min == 2000000
    assert wipro_opp.raw_extracted_payload["financial_year"] == "FY 2027-28"
    assert (
        wipro_opp.official_application_url
        == "https://www.wiprofoundation.org/wipro-foundation-education-fellowship-call-for-applications-2027-28/"
    )
    assert wipro_opp.status == OpportunityStatus.NEEDS_VERIFICATION.value
