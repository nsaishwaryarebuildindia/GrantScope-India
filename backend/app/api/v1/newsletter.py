"""Newsletter subscription endpoint."""

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rate_limit import check_rate_limit
from app.schemas.newsletter import NewsletterSubscribeRequest, NewsletterSubscribeResponse
from app.services.newsletter_service import subscribe_email

router = APIRouter(prefix="/newsletter", tags=["Newsletter"])


@router.post(
    "/subscribe",
    response_model=NewsletterSubscribeResponse,
    status_code=status.HTTP_201_CREATED,
)
def newsletter_subscribe(
    payload: NewsletterSubscribeRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> NewsletterSubscribeResponse:
    check_rate_limit(request, scope="newsletter_subscribe", max_requests=10, window_seconds=60)
    return subscribe_email(db, payload)
