"""Phase 8: Notification architecture with functional mock provider and email adapter interface."""

from abc import ABC, abstractmethod
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.database import utcnow
from app.models.ngo import Notification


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
