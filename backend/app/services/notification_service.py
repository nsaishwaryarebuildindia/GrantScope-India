"""Phase 8: Notification architecture with functional mock provider and email adapter interface."""

import logging
from abc import ABC, abstractmethod
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.database import utcnow
from app.models.enums import AdminApprovalStatus, OpportunityStatus
from app.models.ngo import NGOUser, Notification
from app.models.opportunity import Opportunity
from app.services.email_service import send_opportunity_notification_email
from app.services.matching_service import evaluate_match

logger = logging.getLogger(__name__)


class NotificationProvider(ABC):
    """Provider-independent interface for notification delivery (email/in-app/webhook)."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        raise NotImplementedError

    @abstractmethod
    def send(
        self,
        db: Session,
        *,
        recipient_type: str,
        recipient_id: UUID,
        category: str,
        title: str,
        message: str,
        related_opportunity_id: UUID | None = None,
        channel: str = "in_app",
    ) -> Notification:
        raise NotImplementedError


class MockNotificationProvider(NotificationProvider):
    """Functional local provider persisting in-app notifications & simulating email status."""

    @property
    def provider_name(self) -> str:
        return "mock_in_app"

    def send(
        self,
        db: Session,
        *,
        recipient_type: str,
        recipient_id: UUID,
        category: str,
        title: str,
        message: str,
        related_opportunity_id: UUID | None = None,
        channel: str = "in_app",
    ) -> Notification:
        record = Notification(
            recipient_type=recipient_type,
            recipient_id=recipient_id,
            category=category,
            title=title[:255],
            message=message,
            related_opportunity_id=related_opportunity_id,
            channel=channel,
            delivery_status="mock_sent" if channel == "email" else "delivered",
            is_read=False,
            delivered_at=utcnow(),
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record


def get_notification_provider() -> NotificationProvider:
    return MockNotificationProvider()


def notify_eligible_ngos_for_opportunity(
    db: Session,
    opp: Opportunity,
    *,
    min_match_score: int = 40,
    max_emails: int = 25,
    send_emails: bool = False,
) -> dict[str, int]:
    """Create duplicate-safe funding alerts for verified, opted-in, matching NGOs.

    Safety guarantees:
    - Never notifies about pending, rejected, or unpublished opportunities.
    - Never notifies unverified NGOs or NGOs who opted out of funding alerts.
    - Prevents duplicate funding_alert notifications for the same NGO + opportunity.
    - Caps email sends per call to avoid bursts.
    - Defaults to send_emails=False so no automatic bulk emails go out until approved.
    - Contains Resend delivery failures so publication never breaks.
    """
    if (
        opp.status != OpportunityStatus.PUBLISHED.value
        or opp.admin_approval_status != AdminApprovalStatus.APPROVED.value
    ):
        return {
            "notified": 0,
            "emails_sent": 0,
            "emails_failed": 0,
            "skipped_duplicate": 0,
            "skipped_ineligible": 0,
            "blocked_unpublished": 1,
        }

    settings = get_settings()
    can_send_email = bool(send_emails and settings.resend_api_key.strip())
    frontend_base = (
        settings.cors_origin_list[0] if settings.cors_origin_list else "http://localhost:3000"
    ).rstrip("/")
    opp_url = f"{frontend_base}/opportunities/{opp.slug}"

    ngos = (
        db.scalars(
            select(NGOUser)
            .options(joinedload(NGOUser.profile))
            .where(
                NGOUser.is_active.is_(True),
                NGOUser.is_email_verified.is_(True),
                NGOUser.notify_funding_alerts.is_(True),
            )
        )
        .unique()
        .all()
    )

    notified = 0
    emails_sent = 0
    emails_failed = 0
    skipped_duplicate = 0
    skipped_ineligible = 0

    for user in ngos:
        if user.profile is None:
            skipped_ineligible += 1
            continue

        match = evaluate_match(user.profile, opp)
        if (
            match["match_score"] < min_match_score
            or match["eligibility_status"] == "insufficient_information"
        ):
            skipped_ineligible += 1
            continue

        existing = db.scalar(
            select(Notification.id).where(
                Notification.recipient_type == "ngo",
                Notification.recipient_id == user.id,
                Notification.related_opportunity_id == opp.id,
                Notification.category == "funding_alert",
            )
        )
        if existing is not None:
            skipped_duplicate += 1
            continue

        summary = opp.short_description or f"Matched at {match['match_score']}% based on your NGO profile."
        channel = "in_app"
        delivery_status = "delivered"

        if can_send_email and emails_sent + emails_failed < max_emails:
            channel = "email"
            try:
                res = send_opportunity_notification_email(
                    to_email=user.email,
                    opportunity_title=opp.title,
                    summary=summary,
                    opportunity_url=opp_url,
                )
                if res.accepted:
                    delivery_status = "sent"
                    emails_sent += 1
                else:
                    delivery_status = "failed"
                    emails_failed += 1
            except Exception as exc:
                logger.warning("Funding alert email failed (%s).", type(exc).__name__)
                delivery_status = "failed"
                emails_failed += 1

        db.add(
            Notification(
                recipient_type="ngo",
                recipient_id=user.id,
                category="funding_alert",
                title=f"New Match ({match['match_score']}%): {opp.title}"[:255],
                message=summary,
                related_opportunity_id=opp.id,
                channel=channel,
                delivery_status=delivery_status,
                is_read=False,
                delivered_at=utcnow(),
            )
        )
        notified += 1

    if notified:
        db.commit()

    return {
        "notified": notified,
        "emails_sent": emails_sent,
        "emails_failed": emails_failed,
        "skipped_duplicate": skipped_duplicate,
        "skipped_ineligible": skipped_ineligible,
        "blocked_unpublished": 0,
    }
