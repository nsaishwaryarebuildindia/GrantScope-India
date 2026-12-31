"""Opportunity query, filtering, sorting, pagination, and live stats service."""

import math
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import String, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.automation.freshness import india_today
from app.models.enums import OpportunityStatus
from app.models.opportunity import Opportunity
from app.models.taxonomy import Category, Organisation, Sector
from app.schemas.common import PaginatedResponse, PlatformStats
from app.schemas.opportunity import OpportunityDetail, OpportunityRef, OpportunitySummary
from app.schemas.taxonomy import CategoryRead, OrganisationRead, SectorRead


def _non_expired_clause(today: date):
    """Allow opportunities with no confirmed deadline or a deadline today/in the future."""
    return or_(
        Opportunity.application_deadline.is_(None),
        Opportunity.application_deadline >= today,
    )


def _to_ref(obj: Category | Sector | Organisation | None) -> OpportunityRef | None:
    if obj is None:
        return None
    return OpportunityRef(id=obj.id, name=obj.name, slug=obj.slug)


def serialize_opportunity_summary(opp: Opportunity) -> OpportunitySummary:
    org_name = opp.organisation.name if opp.organisation else opp.organisation_name_raw
    return OpportunitySummary(
        id=opp.id,
        slug=opp.slug,
        title=opp.title,
        organisation_name=org_name,
        organisation=_to_ref(opp.organisation),
        category=_to_ref(opp.category),
        sector=_to_ref(opp.sector),
        opportunity_type=opp.opportunity_type,
        short_description=opp.short_description,
        geographic_eligibility=opp.geographic_eligibility,
        state_eligibility=opp.state_eligibility,
        funding_amount_text=opp.funding_amount_text,
        currency=opp.currency,
        opening_date=opp.opening_date,
        application_deadline=opp.application_deadline,
        published_at=opp.published_at,
        last_verified_at=opp.last_verified_at,
        eligible_applicants=opp.eligible_applicants,
        original_source_url=opp.original_source_url,
        status=opp.status,
        is_featured=opp.is_featured,
    )


def serialize_opportunity_detail(opp: Opportunity) -> OpportunityDetail:
    org_name = opp.organisation.name if opp.organisation else opp.organisation_name_raw
    raw_payload = opp.raw_extracted_payload or {}
    financial_year = (
        str(raw_payload.get("financial_year")).strip()
        if isinstance(raw_payload, dict) and raw_payload.get("financial_year")
        else None
    )
    return OpportunityDetail(
        id=opp.id,
        slug=opp.slug,
        title=opp.title,
        organisation_name=org_name,
        organisation=_to_ref(opp.organisation),
        category=_to_ref(opp.category),
        sector=_to_ref(opp.sector),
        opportunity_type=opp.opportunity_type,
        short_description=opp.short_description,
        geographic_eligibility=opp.geographic_eligibility,
        state_eligibility=opp.state_eligibility,
        funding_amount_text=opp.funding_amount_text,
        currency=opp.currency,
        opening_date=opp.opening_date,
        application_deadline=opp.application_deadline,
        published_at=opp.published_at,
        last_verified_at=opp.last_verified_at,
        eligible_applicants=opp.eligible_applicants,
        original_source_url=opp.original_source_url,
        status=opp.status,
        is_featured=opp.is_featured,
        organisation_website=opp.organisation_website,
        description=opp.description,
        funding_amount_min=opp.funding_amount_min,
        funding_amount_max=opp.funding_amount_max,
        district_eligibility=opp.district_eligibility,
        registration_requirements=opp.registration_requirements,
        required_documents=opp.required_documents,
        announcement_date=opp.announcement_date,
        official_application_url=opp.official_application_url,
        financial_year=financial_year,
        ai_extraction_confidence=opp.ai_extraction_confidence,
        admin_approval_status=opp.admin_approval_status,
        created_at=opp.created_at,
        updated_at=opp.updated_at,
    )


def get_platform_stats(db: Session) -> PlatformStats:
    """Compute strictly live statistics from the database."""
    today = india_today()
    recent_cutoff = datetime.now(timezone.utc) - timedelta(days=30)

    total_published = db.scalar(
        select(func.count(Opportunity.id)).where(
            Opportunity.status == OpportunityStatus.PUBLISHED.value,
            _non_expired_clause(today),
        )
    ) or 0

    open_opportunities = db.scalar(
        select(func.count(Opportunity.id)).where(
            Opportunity.status == OpportunityStatus.PUBLISHED.value,
            _non_expired_clause(today),
        )
    ) or 0

    funding_organisations = db.scalar(select(func.count(Organisation.id))) or 0

    added_recently = db.scalar(
        select(func.count(Opportunity.id)).where(
            Opportunity.status == OpportunityStatus.PUBLISHED.value,
            _non_expired_clause(today),
            Opportunity.published_at >= recent_cutoff,
        )
    ) or 0

    return PlatformStats(
        total_published_opportunities=total_published,
        open_opportunities=open_opportunities,
        funding_organisations=funding_organisations,
        opportunities_added_recently=added_recently,
    )


def list_categories_with_counts(db: Session) -> list[CategoryRead]:
    today = india_today()
    count_subq = (
        select(
            Opportunity.category_id,
            func.count(Opportunity.id).label("cnt"),
        )
        .where(
            Opportunity.status == OpportunityStatus.PUBLISHED.value,
            _non_expired_clause(today),
        )
        .group_by(Opportunity.category_id)
        .subquery()
    )
    rows = db.execute(
        select(Category, func.coalesce(count_subq.c.cnt, 0))
        .outerjoin(count_subq, Category.id == count_subq.c.category_id)
        .where(Category.is_active.is_(True))
        .order_by(Category.display_order.asc(), Category.name.asc())
    ).all()

    return [
        CategoryRead(
            id=cat.id,
            name=cat.name,
            slug=cat.slug,
            description=cat.description,
            icon=cat.icon,
            display_order=cat.display_order,
            is_active=cat.is_active,
            opportunity_count=count,
        )
        for cat, count in rows
    ]


def get_category_by_slug(db: Session, slug: str) -> CategoryRead | None:
    today = india_today()
    cat = db.scalar(
        select(Category).where(Category.slug == slug, Category.is_active.is_(True))
    )
    if cat is None:
        return None
    count = db.scalar(
        select(func.count(Opportunity.id)).where(
            Opportunity.category_id == cat.id,
            Opportunity.status == OpportunityStatus.PUBLISHED.value,
            _non_expired_clause(today),
        )
    ) or 0
    return CategoryRead(
        id=cat.id,
        name=cat.name,
        slug=cat.slug,
        description=cat.description,
        icon=cat.icon,
        display_order=cat.display_order,
        is_active=cat.is_active,
        opportunity_count=count,
    )


def list_sectors_with_counts(db: Session) -> list[SectorRead]:
    today = india_today()
    count_subq = (
        select(
            Opportunity.sector_id,
            func.count(Opportunity.id).label("cnt"),
        )
        .where(
            Opportunity.status == OpportunityStatus.PUBLISHED.value,
            _non_expired_clause(today),
        )
        .group_by(Opportunity.sector_id)
        .subquery()
    )
    rows = db.execute(
        select(Sector, func.coalesce(count_subq.c.cnt, 0))
        .outerjoin(count_subq, Sector.id == count_subq.c.sector_id)
        .where(Sector.is_active.is_(True))
        .order_by(Sector.name.asc())
    ).all()

    return [
        SectorRead(
            id=sec.id,
            name=sec.name,
            slug=sec.slug,
            description=sec.description,
            is_active=sec.is_active,
            opportunity_count=count,
        )
        for sec, count in rows
    ]


def list_organisations_with_counts(db: Session) -> list[OrganisationRead]:
    today = india_today()
    count_subq = (
        select(
            Opportunity.organisation_id,
            func.count(Opportunity.id).label("cnt"),
        )
        .where(
            Opportunity.status == OpportunityStatus.PUBLISHED.value,
            _non_expired_clause(today),
        )
        .group_by(Opportunity.organisation_id)
        .subquery()
    )
    rows = db.execute(
        select(Organisation, func.coalesce(count_subq.c.cnt, 0))
        .outerjoin(count_subq, Organisation.id == count_subq.c.organisation_id)
        .order_by(Organisation.name.asc())
    ).all()

    return [
        OrganisationRead(
            id=org.id,
            name=org.name,
            slug=org.slug,
            organisation_type=org.organisation_type,
            website_url=org.website_url,
            description=org.description,
            headquarters_state=org.headquarters_state,
            is_verified=org.is_verified,
            opportunity_count=count,
        )
        for org, count in rows
    ]


def list_published_opportunities(
    db: Session,
    *,
    q: str | None = None,
    category: str | None = None,
    opportunity_type: str | None = None,
    sector: str | None = None,
    organisation: str | None = None,
    state: str | None = None,
    district: str | None = None,
    min_amount: Decimal | None = None,
    max_amount: Decimal | None = None,
    deadline_before: date | None = None,
    deadline_after: date | None = None,
    eligibility: str | None = None,
    status_filter: str | None = None,
    sort: str = "newest",
    page: int = 1,
    page_size: int = 12,
) -> PaginatedResponse[OpportunitySummary]:
    """Search, filter, sort, and paginate published opportunities.

    By default, expired opportunities (status='expired' or deadline < today IST)
    are excluded. Opportunities with missing (NULL) deadlines remain visible.
    Passing status_filter='expired' explicitly returns expired records.
    """
    today = india_today()
    stmt = (
        select(Opportunity)
        .options(
            joinedload(Opportunity.organisation),
            joinedload(Opportunity.category),
            joinedload(Opportunity.sector),
        )
    )

    if status_filter == "expired":
        stmt = stmt.where(
            or_(
                Opportunity.status == OpportunityStatus.EXPIRED.value,
                (
                    (Opportunity.status == OpportunityStatus.PUBLISHED.value)
                    & Opportunity.application_deadline.is_not(None)
                    & (Opportunity.application_deadline < today)
                ),
            )
        )
    else:
        stmt = stmt.where(
            Opportunity.status == OpportunityStatus.PUBLISHED.value,
            _non_expired_clause(today),
        )

    if q and q.strip():
        pattern = f"%{q.strip()}%"
        stmt = stmt.outerjoin(Opportunity.organisation).outerjoin(Opportunity.sector)
        stmt = stmt.where(
            or_(
                Opportunity.title.ilike(pattern),
                Opportunity.short_description.ilike(pattern),
                Opportunity.description.ilike(pattern),
                Opportunity.organisation_name_raw.ilike(pattern),
                Organisation.name.ilike(pattern),
                Sector.name.ilike(pattern),
            )
        )

    if category:
        stmt = stmt.join(Opportunity.category).where(Category.slug == category)
    if opportunity_type and opportunity_type.strip():
        stmt = stmt.where(Opportunity.opportunity_type == opportunity_type.strip())
    if sector:
        stmt = stmt.join(Opportunity.sector, isouter=False).where(Sector.slug == sector)
    if organisation:
        stmt = stmt.join(Opportunity.organisation, isouter=False).where(
            Organisation.slug == organisation
        )
    if state and state.strip():
        stmt = stmt.where(
            or_(
                Opportunity.geographic_eligibility.ilike(f"%{state.strip()}%"),
                Opportunity.state_eligibility.cast(String).ilike(f"%{state.strip()}%")
                if hasattr(Opportunity.state_eligibility, "cast")
                else False,
            )
        )
    if district and district.strip():
        stmt = stmt.where(
            Opportunity.geographic_eligibility.ilike(f"%{district.strip()}%")
        )
    if min_amount is not None:
        stmt = stmt.where(
            or_(
                Opportunity.funding_amount_max >= min_amount,
                Opportunity.funding_amount_min >= min_amount,
            )
        )
    if max_amount is not None:
        stmt = stmt.where(
            or_(
                Opportunity.funding_amount_min <= max_amount,
                Opportunity.funding_amount_max <= max_amount,
            )
        )
    if deadline_before is not None:
        stmt = stmt.where(Opportunity.application_deadline <= deadline_before)
    if deadline_after is not None:
        stmt = stmt.where(Opportunity.application_deadline >= deadline_after)
    if eligibility and eligibility.strip():
        stmt = stmt.where(
            or_(
                Opportunity.eligible_applicants.ilike(f"%{eligibility.strip()}%"),
                Opportunity.registration_requirements.ilike(f"%{eligibility.strip()}%"),
            )
        )

    if status_filter == "upcoming":
        stmt = stmt.where(
            Opportunity.opening_date.is_not(None),
            Opportunity.opening_date > today,
        )
    elif status_filter == "open":
        stmt = stmt.where(
            or_(
                Opportunity.opening_date.is_(None),
                Opportunity.opening_date <= today,
            ),
            _non_expired_clause(today),
        )
    elif status_filter == "closing_soon":
        soon = today + timedelta(days=30)
        stmt = stmt.where(
            Opportunity.application_deadline >= today,
            Opportunity.application_deadline <= soon,
        )

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0

    if sort == "oldest":
        stmt = stmt.order_by(Opportunity.published_at.asc(), Opportunity.created_at.asc())
    elif sort == "closing_soon":
        stmt = stmt.order_by(
            Opportunity.application_deadline.asc().nulls_last(),
            Opportunity.published_at.desc(),
        )
    elif sort == "funding_amount":
        stmt = stmt.order_by(
            func.coalesce(Opportunity.funding_amount_max, Opportunity.funding_amount_min).desc().nulls_last(),
            Opportunity.published_at.desc(),
        )
    elif sort == "relevance" and q and q.strip():
        q_term = f"%{q.strip()}%"
        from sqlalchemy import case

        score_expr = (
            case((Opportunity.title.ilike(q_term), 3), else_=0)
            + case((Opportunity.short_description.ilike(q_term), 2), else_=0)
            + case((Opportunity.description.ilike(q_term), 1), else_=0)
        )
        stmt = stmt.order_by(score_expr.desc(), Opportunity.published_at.desc())
    elif sort == "organisation_name":
        stmt = stmt.outerjoin(Opportunity.organisation).order_by(
            func.coalesce(Organisation.name, Opportunity.organisation_name_raw).asc()
        )
    else:
        stmt = stmt.order_by(Opportunity.published_at.desc(), Opportunity.created_at.desc())

    offset = (page - 1) * page_size
    results = db.scalars(stmt.offset(offset).limit(page_size)).unique().all()
    total_pages = math.ceil(total / page_size) if total > 0 else 0

    return PaginatedResponse(
        items=[serialize_opportunity_summary(item) for item in results],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


def get_featured_opportunities(db: Session, limit: int = 6) -> list[OpportunitySummary]:
    today = india_today()
    rows = (
        db.scalars(
            select(Opportunity)
            .options(
                joinedload(Opportunity.organisation),
                joinedload(Opportunity.category),
                joinedload(Opportunity.sector),
            )
            .where(
                Opportunity.status == OpportunityStatus.PUBLISHED.value,
                Opportunity.is_featured.is_(True),
                _non_expired_clause(today),
            )
            .order_by(Opportunity.published_at.desc())
            .limit(limit)
        )
        .unique()
        .all()
    )
    return [serialize_opportunity_summary(row) for row in rows]


def get_closing_soon_opportunities(
    db: Session, days: int = 30, limit: int = 6
) -> list[OpportunitySummary]:
    today = india_today()
    cutoff = today + timedelta(days=days)
    rows = (
        db.scalars(
            select(Opportunity)
            .options(
                joinedload(Opportunity.organisation),
                joinedload(Opportunity.category),
                joinedload(Opportunity.sector),
            )
            .where(
                Opportunity.status == OpportunityStatus.PUBLISHED.value,
                Opportunity.application_deadline >= today,
                Opportunity.application_deadline <= cutoff,
            )
            .order_by(Opportunity.application_deadline.asc())
            .limit(limit)
        )
        .unique()
        .all()
    )
    return [serialize_opportunity_summary(row) for row in rows]


def get_published_opportunity_by_slug(db: Session, slug: str) -> OpportunityDetail | None:
    opp = db.scalar(
        select(Opportunity)
        .options(
            joinedload(Opportunity.organisation),
            joinedload(Opportunity.category),
            joinedload(Opportunity.sector),
        )
        .where(
            Opportunity.slug == slug,
            Opportunity.status == OpportunityStatus.PUBLISHED.value,
        )
    )
    if opp is None:
        return None
    return serialize_opportunity_detail(opp)
