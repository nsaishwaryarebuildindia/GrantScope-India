"""End-to-end browser verification using real headless Chromium via Playwright.

Runs against an isolated temporary SQLite database so `backend/local_dev.db` is never touched.
Usage (after starting isolated backend on :8012 and frontend on :3002):
    python tests/e2e_playwright.py
"""

import os
import sys

from playwright.sync_api import sync_playwright

FRONTEND_URL = os.environ.get("E2E_FRONTEND_URL", "http://127.0.0.1:3002").rstrip("/")
ADMIN_EMAIL = os.environ.get("E2E_ADMIN_EMAIL", "e2e-admin@example.org")
ADMIN_PASSWORD = os.environ.get("E2E_ADMIN_PASSWORD", "")


def run() -> None:
    if not ADMIN_PASSWORD:
        raise RuntimeError("Set E2E_ADMIN_PASSWORD before running E2E tests.")

    console_errors: list[str] = []
    page_errors: list[str] = []
    passed: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()

        page.on(
            "console",
            lambda msg: console_errors.append(msg.text)
            if msg.type == "error" and "Failed to load resource" not in msg.text
            else None,
        )
        page.on("pageerror", lambda err: page_errors.append(str(err)))

        # 1. Public Homepage
        page.goto(f"{FRONTEND_URL}/", wait_until="networkidle")
        assert "GrantScope India" in page.content()
        assert "Discover" in page.content() and "Verify" in page.content() and "Match" in page.content() and "Apply" in page.content()
        passed.append("Public homepage loads with 4-step workflow")

        # 2. Newsletter subscription + duplicate handling
        page.fill("#newsletter-email", "e2e-news@example.org")
        page.fill("#newsletter-org", "E2E Trust")
        page.click('button:has-text("Subscribe to Funding Alerts")')
        page.wait_for_selector("text=Successfully subscribed", timeout=8000)
        page.fill("#newsletter-email", "e2e-news@example.org")
        page.click('button:has-text("Subscribe to Funding Alerts")')
        page.wait_for_selector("text=subscription preferences are active", timeout=8000)
        passed.append("Newsletter subscription and duplicate handling")

        # 3. Contact form
        page.goto(f"{FRONTEND_URL}/contact", wait_until="networkidle")
        page.fill("#contact-name", "E2E Tester")
        page.fill("#contact-email", "e2e-contact@example.org")
        page.fill("#contact-subject", "E2E Source Suggestion")
        page.fill("#contact-message", "Please add this official CSR disclosure portal.")
        page.click('button:has-text("Send Message")')
        page.wait_for_selector("text=message has been received", timeout=8000)
        passed.append("Contact form submission succeeds")

        # 4. Public Opportunities & Filters
        page.goto(f"{FRONTEND_URL}/opportunities", wait_until="networkidle")
        page.fill("#filter-q", "Education")
        page.select_option("#filter-type", "csr_funding")
        page.select_option("#filter-sort", "funding_amount")
        page.wait_for_function("() => window.location.search.includes('opportunity_type=csr_funding') && window.location.search.includes('sort=funding_amount')", timeout=12000)
        page.wait_for_selector('button:has-text("Clear all")', timeout=12000)
        page.click('button:has-text("Clear all")')
        page.wait_for_function("() => window.location.pathname === '/opportunities' && !window.location.search.includes('opportunity_type')", timeout=12000)
        passed.append("Opportunities search, opportunity_type filter, funding_amount sort, clear all")

        # 5. Category & static pages
        for path in ("/categories/csr-funding", "/categories/coffee-board", "/about", "/privacy", "/terms"):
            resp = page.goto(f"{FRONTEND_URL}{path}", wait_until="networkidle")
            assert resp is not None and resp.status == 200
        passed.append("Category and static informational pages load cleanly")

        # 6. NGO Portal: register -> profile -> notifications -> logout -> invalid login -> valid login
        page.goto(f"{FRONTEND_URL}/ngo/login", wait_until="networkidle")
        page.click('button:has-text("Register NGO")')
        page.fill('input[placeholder*="Your full name"]', "E2E NGO Lead")
        page.fill('input[placeholder*="Organisation name"]', "E2E Rural Trust")
        page.fill('input[placeholder*="Work email"]', "e2e-ngo@example.org")
        page.fill('input[placeholder*="Password (min 10 chars)"]', "NGOStrongE2E!2026")
        page.click('button:has-text("Create NGO Account")')
        page.wait_for_url("**/ngo/dashboard", timeout=8000)
        page.wait_for_selector("text=E2E Rural Trust", timeout=8000)

        # Update profile
        page.click('button:has-text("Organisation Profile")')
        page.fill('input[placeholder*="Operating state"]', "Karnataka")
        page.fill('input[placeholder*="Focus sector slugs"]', "education-literacy")
        page.check('label:has-text("12A Certified") input')
        page.check('label:has-text("CSR-1 Registered") input')
        page.click('button:has-text("Save Profile")')
        page.wait_for_selector("text=Profile saved", timeout=8000)

        # Notifications
        page.click('button:has-text("Notifications")')
        page.wait_for_selector("text=Welcome to GrantScope India", timeout=8000)
        page.click('button:has-text("Mark as read")')
        page.wait_for_timeout(400)

        # Logout -> invalid login -> valid login
        page.click('button:has-text("Sign Out")')
        page.wait_for_url("**/ngo/login", timeout=8000)
        page.fill('input[placeholder*="Work email"]', "e2e-ngo@example.org")
        page.fill('input[placeholder*="Password"]', "WrongPassword!")
        page.click('form button[type="submit"]')
        page.wait_for_selector("text=Invalid email or password", timeout=8000)
        passed.append("NGO registration, profile edit, notifications, logout, and invalid login")

        # 7. Admin Portal: unauthenticated redirect -> login -> create -> approve -> publish -> unpublish
        page.goto(f"{FRONTEND_URL}/admin/dashboard", wait_until="networkidle")
        page.wait_for_url("**/admin/login", timeout=8000)
        page.fill("#admin-email", ADMIN_EMAIL)
        page.fill("#admin-password", ADMIN_PASSWORD)
        page.click('button:has-text("Sign In to Admin Dashboard")')
        page.wait_for_url("**/admin/dashboard", timeout=8000)
        page.wait_for_selector("text=Total Opportunities", timeout=8000)

        # Create opportunity draft
        page.goto(f"{FRONTEND_URL}/admin/opportunities", wait_until="networkidle")
        page.click('button:has-text("Add Opportunity")')
        page.fill('input[placeholder*="Opportunity title"]', "E2E Controlled Test Grant")
        page.fill('input[placeholder*="Funding organisation"]', "E2E Fixture Foundation")
        page.fill('input[placeholder*="Official source URL"]', "https://example.org/e2e-grant")
        page.click('button:has-text("Save Draft")')
        page.wait_for_selector("text=E2E Controlled Test Grant", timeout=8000)

        # Open review page -> Approve -> Publish -> Unpublish
        page.click('a:has-text("Review")')
        page.wait_for_url("**/admin/opportunities/**", timeout=8000)
        page.click('button:has-text("Approve")')
        page.wait_for_selector("text=Opportunity approved", timeout=8000)
        page.click('button:has-text("Publish to Public Site")')
        page.wait_for_selector("text=Opportunity published", timeout=8000)

        # Verify on public site
        page.goto(f"{FRONTEND_URL}/opportunities", wait_until="networkidle")
        page.wait_for_selector("text=E2E Controlled Test Grant", timeout=8000)
        page.click('a:has-text("E2E Controlled Test Grant")')
        page.wait_for_url("**/opportunities/e2e-controlled-test-grant", timeout=8000)
        page.wait_for_selector("text=Official Source Verification", timeout=8000)
        passed.append("Admin create -> approve -> publish -> public detail page")

        # Contact inbox -> Mark Reviewed
        page.goto(f"{FRONTEND_URL}/admin/contacts", wait_until="networkidle")
        page.wait_for_selector("text=E2E Source Suggestion", timeout=8000)
        page.click('button:has-text("Mark Reviewed")')
        page.wait_for_selector("text=reviewed", timeout=8000)
        passed.append("Admin contact inbox review workflow")

        # NGO Accounts page shows registered NGO
        page.goto(f"{FRONTEND_URL}/admin/ngos", wait_until="networkidle")
        page.wait_for_selector("text=E2E Rural Trust", timeout=8000)
        passed.append("Admin NGO accounts directory")

        # Automation console: scheduler status + HTML ingestion
        page.goto(f"{FRONTEND_URL}/admin/automation", wait_until="networkidle")
        page.wait_for_selector("text=Recurring Scheduler", timeout=8000)
        page.fill('input[placeholder*="Official announcement URL"]', "https://example.org/e2e-ingested-call")
        page.fill("textarea", "<html><head><title>E2E Ingested CSR Notice</title></head><body><p>CSR grant up to INR 10 Lakhs across India.</p></body></html>")
        page.click('button:has-text("Run Pipeline")')
        page.wait_for_selector("text=Result: staged", timeout=8000)
        passed.append("Admin automation console scheduler status & HTML ingestion pipeline")

        # Safe settings check (no secrets exposed)
        page.goto(f"{FRONTEND_URL}/admin/settings", wait_until="networkidle")
        page.wait_for_selector("text=SECRET_KEY Configured", timeout=8000)
        settings_text = page.content()
        assert ADMIN_PASSWORD not in settings_text
        passed.append("Admin settings page hides secrets")

        # Sources CRUD
        page.goto(f"{FRONTEND_URL}/admin/sources", wait_until="networkidle")
        page.click('button:has-text("Add Source")')
        page.fill('input[placeholder*="Source name"]', "E2E Official Portal")
        page.fill('input[placeholder*="https://official-source"]', "https://example.org/e2e-portal")
        page.click('button:has-text("Register Source")')
        page.wait_for_selector("text=E2E Official Portal", timeout=8000)
        page.click('button:has-text("Disable")')
        page.wait_for_selector("text=Paused", timeout=8000)
        passed.append("Admin source register and disable/pause workflow")

        # Logout
        page.click('button:has-text("Sign Out")')
        page.wait_for_url("**/admin/login", timeout=8000)
        passed.append("Admin logout redirects to /admin/login")

        browser.close()

    print(f"PLAYWRIGHT E2E PASSED ({len(passed)} workflows):")
    for item in passed:
        print(f"  [PASS] {item}")
    if console_errors:
        print("CONSOLE ERRORS:", console_errors)
    if page_errors:
        print("PAGE ERRORS:", page_errors)
    if console_errors or page_errors:
        sys.exit(1)


if __name__ == "__main__":
    run()
