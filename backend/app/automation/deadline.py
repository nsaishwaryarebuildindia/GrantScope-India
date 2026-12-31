"""Module I: Deadline tracking and automated expiry sweep service."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.automation.base import DeadlineAssessment
from app.automation.freshness import india_today
from app.models.automation import AutomationLog
from app.models.enums import LogLevel, OpportunityStatus
from app.models.opportunity import Opportunity


def assess_deadline(
    application_deadline: date | None,
    *,
    reference_date: date | None = None,
    closing_soon_days: int = 30,
) -> DeadlineAssessment:
    """Evaluate whether a deadline is upcoming, closing soon, or expired."""
    if application_deadline is None:
        return DeadlineAssessment(
            application_deadline=None,
            is_expired=False,
            days_remaining=None,
            is_closing_soon=False,
        )

    today = reference_date or india_today()
    days_remaining = (application_deadline - today).days
    return DeadlineAssessment(
        application_deadline=application_deadline,
        is_expired=days_remaining < 0,
        days_remaining=days_remaining,
        is_closing_soon=0 <= days_remaining <= closing_soon_days,
    )


def sweep_expired_opportunities(
    db: Session,
    *,
    reference_date: date | None = None,
) -> dict[str, object]:
    """Transition published opportunities with a confirmed past deadline to status='expired'.

    Safety guarantees:
    - Uses timezone-aware today in Asia/Kolkata (via india_today()).
    - Only transitions records with status='published' and a non-null application_deadline < today.
    - Never expires records with missing/uncertain (NULL) deadlines.
    - Never rejects or modifies records awaiting verification (needs_verification, etc.).
    - Idempotent: subsequent runs on the same day find zero already-expired records.
    - Records an AutomationLog audit entry for every status transition.
    """
    today = reference_date or india_today()
    stale_published = db.scalars(
        select(Opportunity).where(
            Opportunity.status == OpportunityStatus.PUBLISHED.value,
            Opportunity.application_deadline.is_not(None),
            Opportunity.application_deadline < today,
        )
    ).all()

    expired_ids: list[str] = []
    for opp in stale_published:
        previous_status = opp.status
        opp.status = OpportunityStatus.EXPIRED.value
        expired_ids.append(str(opp.id))
        db.add(
            AutomationLog(
                module_name="deadline_expiry_sweep",
                level=LogLevel.INFO.value,
                event_type="opportunity_expired",
                message=(
                    f"Opportunity '{opp.title}' transitioned from {previous_status} to expired "
                    f"(deadline {opp.application_deadline.isoformat()} < {today.isoformat()} IST)."
                ),
                opportunity_id=opp.id,
                source_id=opp.source_id,
                details={
                    "previous_status": previous_status,
                    "new_status": OpportunityStatus.EXPIRED.value,
                    "application_deadline": opp.application_deadline.isoformat(),
                    "reference_date": today.isoformat(),
                    "timezone": "Asia/Kolkata",
                },
            )
        )

    if expired_ids:
        db.commit()

    return {
        "reference_date": today.isoformat(),
        "expired_count": len(expired_ids),
        "expired_opportunity_ids": expired_ids,
    }
