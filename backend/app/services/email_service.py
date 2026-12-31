"""Reusable Resend Email API service (official REST endpoint via httpx).

Never logs or exposes RESEND_API_KEY. Never claims final inbox delivery —
only reports whether the Resend API accepted the send request.
"""

import html
import logging
from dataclasses import dataclass

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

RESEND_API_URL = "https://api.resend.com/emails"


@dataclass(slots=True)
class EmailSendResult:
    """Structured result returned by Resend API send attempts."""

    accepted: bool
    email_id: str | None = None
    http_status: int | None = None
    error: str | None = None


def send_email(
    *,
    to_email: str,
    subject: str,
    html_body: str,
    text_body: str | None = None,
    from_email: str | None = None,
    timeout: float = 15.0,
) -> EmailSendResult:
    """Send a single email via the official Resend REST API."""
    settings = get_settings()
    api_key = settings.resend_api_key.strip()
    if not api_key:
        return EmailSendResult(
            accepted=False,
            error="RESEND_API_KEY is not configured.",
        )

    sender = (from_email or settings.resend_from_email or "onboarding@resend.dev").strip()
    payload: dict[str, object] = {
        "from": sender,
        "to": [to_email.strip()],
        "subject": subject.strip(),
        "html": html_body,
    }
    if text_body:
        payload["text"] = text_body

    try:
        with httpx.Client(timeout=timeout) as client:
            response = client.post(
                RESEND_API_URL,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
    except httpx.HTTPError as exc:
        logger.error("Resend email request failed (%s).", type(exc).__name__)
        return EmailSendResult(
            accepted=False,
            error=f"Network error: {type(exc).__name__}",
        )

    if response.status_code in (200, 201, 202):
        data = response.json() if response.content else {}
        email_id = str(data["id"]) if isinstance(data, dict) and data.get("id") else None
        logger.info("Resend accepted email request (status=%s, id=%s).", response.status_code, email_id)
        return EmailSendResult(
            accepted=True,
            email_id=email_id,
            http_status=response.status_code,
        )

    err_msg = f"Resend API returned HTTP {response.status_code}"
    try:
        err_body = response.json()
        if isinstance(err_body, dict) and err_body.get("message"):
            err_msg = str(err_body["message"])[:200]
    except Exception:
        pass
    logger.warning("Resend rejected email request (status=%s).", response.status_code)
    return EmailSendResult(
        accepted=False,
        http_status=response.status_code,
        error=err_msg,
    )


def send_ngo_welcome_email(to_email: str, full_name: str, organisation_name: str) -> EmailSendResult:
    safe_name = html.escape(full_name)
    safe_org = html.escape(organisation_name)
    subject = "Welcome to GrantScope India"
    html_body = (
        f"<p>Hello {safe_name},</p>"
        f"<p>Your NGO portal account for <strong>{safe_org}</strong> is ready on GrantScope India.</p>"
        "<p>Complete your organisation profile to view matched CSR funding, NGO grants, and government schemes.</p>"
    )
    text_body = (
        f"Hello {full_name},\n\n"
        f"Your NGO portal account for {organisation_name} is ready on GrantScope India.\n"
        "Complete your organisation profile to view matched CSR funding, NGO grants, and government schemes."
    )
    return send_email(to_email=to_email, subject=subject, html_body=html_body, text_body=text_body)


def send_email_verification_email(
    to_email: str,
    full_name: str,
    verify_url: str,
) -> EmailSendResult:
    safe_name = html.escape(full_name)
    safe_url = html.escape(verify_url, quote=True)
    subject = "Verify your GrantScope India email address"
    html_body = (
        f"<p>Hello {safe_name},</p>"
        "<p>Please verify your email address to activate funding opportunity alerts on GrantScope India.</p>"
        f'<p><a href="{safe_url}">Verify Email Address</a></p>'
        "<p>This link expires in 24 hours. If you did not create this account, you can ignore this email.</p>"
    )
    text_body = (
        f"Hello {full_name},\n\n"
        "Please verify your email address to activate funding opportunity alerts on GrantScope India.\n"
        f"Verify link: {verify_url}\n"
        "This link expires in 24 hours."
    )
    return send_email(to_email=to_email, subject=subject, html_body=html_body, text_body=text_body)


def send_password_reset_email(to_email: str, reset_url: str) -> EmailSendResult:
    safe_url = html.escape(reset_url, quote=True)
    subject = "Reset your GrantScope India password"
    html_body = (
        "<p>We received a request to reset your GrantScope India password.</p>"
        f'<p><a href="{safe_url}">Reset Password</a></p>'
        "<p>If you did not request this, you can safely ignore this email.</p>"
    )
    text_body = (
        "We received a request to reset your GrantScope India password.\n"
        f"Reset link: {reset_url}\n"
        "If you did not request this, you can safely ignore this email."
    )
    return send_email(to_email=to_email, subject=subject, html_body=html_body, text_body=text_body)


def send_opportunity_notification_email(
    to_email: str,
    opportunity_title: str,
    summary: str,
    opportunity_url: str,
) -> EmailSendResult:
    safe_title = html.escape(opportunity_title)
    safe_summary = html.escape(summary)
    safe_url = html.escape(opportunity_url, quote=True)
    subject = f"New funding match: {opportunity_title}"
    html_body = (
        f"<h2>{safe_title}</h2>"
        f"<p>{safe_summary}</p>"
        f'<p><a href="{safe_url}">View opportunity details</a></p>'
    )
    text_body = f"{opportunity_title}\n\n{summary}\n\nView details: {opportunity_url}"
    return send_email(to_email=to_email, subject=subject, html_body=html_body, text_body=text_body)


def send_contact_acknowledgement_email(to_email: str, name: str, subject: str) -> EmailSendResult:
    safe_name = html.escape(name)
    safe_subject = html.escape(subject)
    ack_subject = f"We received your message: {subject}"
    html_body = (
        f"<p>Hello {safe_name},</p>"
        f"<p>Thank you for contacting GrantScope India regarding <strong>{safe_subject}</strong>.</p>"
        "<p>Our team has recorded your inquiry and will review it shortly.</p>"
    )
    text_body = (
        f"Hello {name},\n\n"
        f"Thank you for contacting GrantScope India regarding '{subject}'.\n"
        "Our team has recorded your inquiry and will review it shortly."
    )
    return send_email(to_email=to_email, subject=ack_subject, html_body=html_body, text_body=text_body)
