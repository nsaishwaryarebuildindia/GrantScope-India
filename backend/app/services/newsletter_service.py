"""Newsletter subscription service."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import utcnow
from app.models.automation import NewsletterSubscriber
from app.schemas.newsletter import NewsletterSubscribeRequest, NewsletterSubscribeResponse


def subscribe_email(
    db: Session, payload: NewsletterSubscribeRequest
) -> NewsletterSubscribeResponse:
    """Create or reactivate a newsletter subscription."""
    normalized_email = str(payload.email).strip().lower()
    existing = db.scalar(
        select(NewsletterSubscriber).where(NewsletterSubscriber.email == normalized_email)
    )

    if existing is not None:
        if not existing.is_active:
            existing.is_active = True
            existing.unsubscribed_at = None
            existing.subscribed_at = utcnow()
        if payload.organisation_name is not None:
            existing.organisation_name = payload.organisation_name.strip() or None
        if payload.preferred_categories is not None:
            existing.preferred_categories = payload.preferred_categories
        db.commit()
        db.refresh(existing)
        return NewsletterSubscribeResponse(
            id=existing.id,
            email=existing.email,
            organisation_name=existing.organisation_name,
            is_active=existing.is_active,
            subscribed_at=existing.subscribed_at,
            message="Your newsletter subscription preferences are active.",
        )

    subscriber = NewsletterSubscriber(
        email=normalized_email,
        organisation_name=payload.organisation_name.strip() if payload.organisation_name else None,
        preferred_categories=payload.preferred_categories,
        is_confirmed=False,
        is_active=True,
        subscribed_at=utcnow(),
    )
    db.add(subscriber)
    db.commit()
    db.refresh(subscriber)
    return NewsletterSubscribeResponse(
        id=subscriber.id,
        email=subscriber.email,
        organisation_name=subscriber.organisation_name,
        is_active=subscriber.is_active,
        subscribed_at=subscriber.subscribed_at,
        message="Successfully subscribed to funding alerts.",
    )
