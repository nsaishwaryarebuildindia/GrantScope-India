"""Public opportunity discovery, search, filter, sort, and detail endpoints."""

from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.common import PaginatedResponse
from app.schemas.opportunity import OpportunityDetail, OpportunitySummary
from app.services.opportunity_service import (
    get_closing_soon_opportunities,
    get_featured_opportunities,
    get_published_opportunity_by_slug,
    list_published_opportunities,
)

router = APIRouter(prefix="/opportunities", tags=["Opportunities"])


@router.get("", response_model=PaginatedResponse[OpportunitySummary])
def list_opportunities(
    q: str | None = Query(default=None, max_length=200),
    category: str | None = Query(default=None, max_length=150),
    opportunity_type: str | None = Query(default=None, max_length=50),
    sector: str | None = Query(default=None, max_length=150),
    organisation: str | None = Query(default=None, max_length=255),
    state: str | None = Query(default=None, max_length=100),
    district: str | None = Query(default=None, max_length=100),
    min_amount: Decimal | None = Query(default=None, ge=0),
    max_amount: Decimal | None = Query(default=None, ge=0),
    deadline_before: date | None = Query(default=None),
    deadline_after: date | None = Query(default=None),
    eligibility: str | None = Query(default=None, max_length=150),
    status: Literal["open", "upcoming", "closing_soon", "expired", "published"] | None = Query(
        default=None
    ),
    sort: Literal[
        "newest",
        "oldest",
        "closing_soon",
        "organisation_name",
        "funding_amount",
        "relevance",
    ] = Query(default="newest"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PaginatedResponse[OpportunitySummary]:
    return list_published_opportunities(
        db,
        q=q,
        category=category,
        opportunity_type=opportunity_type,
        sector=sector,
        organisation=organisation,
        state=state,
        district=district,
        min_amount=min_amount,
        max_amount=max_amount,
        deadline_before=deadline_before,
        deadline_after=deadline_after,
        eligibility=eligibility,
        status_filter=status,
        sort=sort,
        page=page,
        page_size=page_size,
    )


@router.get("/featured", response_model=list[OpportunitySummary])
def featured_opportunities(
    limit: int = Query(default=6, ge=1, le=24),
    db: Session = Depends(get_db),
) -> list[OpportunitySummary]:
    return get_featured_opportunities(db, limit=limit)


@router.get("/closing-soon", response_model=list[OpportunitySummary])
def closing_soon_opportunities(
    days: int = Query(default=30, ge=1, le=180),
    limit: int = Query(default=6, ge=1, le=24),
    db: Session = Depends(get_db),
) -> list[OpportunitySummary]:
    return get_closing_soon_opportunities(db, days=days, limit=limit)


@router.get("/{slug}", response_model=OpportunityDetail)
def opportunity_detail(slug: str, db: Session = Depends(get_db)) -> OpportunityDetail:
    opp = get_published_opportunity_by_slug(db, slug)
    if opp is None:
        raise HTTPException(status_code=404, detail="Opportunity not found.")
    return opp
