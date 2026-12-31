"""Protected administrative REST API endpoints with RBAC and audit logging."""

import math
import re
from datetime import date, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_admin, require_roles
from app.core.config import get_settings
from app.core.database import get_db, utcnow
from app.core.security import hash_password
from app.models.automation import (
    AdminUser,
    AutomationLog,
    ExtractionJob,
    VerificationRecord,
)
from app.models.enums import (
    AdminApprovalStatus,
    AdminRole,
    ExtractionJobStatus,
    OpportunityStatus,
    VerificationDecision,
    VerifierType,
)
from app.models.opportunity import Opportunity
from app.models.source import SourceCheck, SourceRegistry
from app.models.taxonomy import Category, Sector
from app.schemas.admin import (
    AdminOpportunityCreate,
    AdminOpportunityDetailResponse,
    AdminOpportunityUpdate,
    AdminOverviewStats,
    AdminUserCreateRequest,
    AdminUserRead,
    AdminUserUpdateRequest,
    ApprovalActionRequest,
    AutomationLogRead,
    AutomationOverview,
    ExtractionJobRead,
    PendingChangeReviewItem,
    RejectActionRequest,
    SafeSettingsRead,
    SourceCheckRead,
    SourceCreateRequest,
    SourceRegistryDetail,
    SourceRegistryRead,
    SourceUpdateRequest,
    VerificationRecordRead,
)
from app.schemas.common import PaginatedResponse
from app.schemas.opportunity import OpportunitySummary
from app.services.audit_service import log_admin_action
from app.services.opportunity_service import (
    serialize_opportunity_detail,
    serialize_opportunity_summary,
)

router = APIRouter(prefix="/admin", tags=["Admin"])

READ_ROLES = (
    AdminRole.SUPER_ADMIN.value,
    AdminRole.EDITOR.value,
    AdminRole.REVIEWER.value,
    AdminRole.VIEWER.value,
)
REVIEW_ROLES = (
    AdminRole.SUPER_ADMIN.value,
    AdminRole.EDITOR.value,
    AdminRole.REVIEWER.value,
)
EDIT_ROLES = (
    AdminRole.SUPER_ADMIN.value,
    AdminRole.EDITOR.value,
)
SUPER_ROLES = (AdminRole.SUPER_ADMIN.value,)


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
    return slug[:220] or "opportunity"


def _ensure_unique_slug(db: Session, base_slug: str) -> str:
    candidate = base_slug
    counter = 2
    while db.scalar(select(Opportunity.id).where(Opportunity.slug == candidate)) is not None:
        candidate = f"{base_slug}-{counter}"
        counter += 1
    return candidate


def _get_opportunity_or_404(db: Session, opp_id: UUID) -> Opportunity:
    opp = db.scalar(
        select(Opportunity)
        .options(
            joinedload(Opportunity.organisation),
            joinedload(Opportunity.category),
            joinedload(Opportunity.sector),
        )
        .where(Opportunity.id == opp_id)
    )
    if opp is None:
        raise HTTPException(status_code=404, detail="Opportunity not found.")
    return opp


@router.get("/overview", response_model=AdminOverviewStats)
def admin_overview(
    db: Session = Depends(get_db),
    _admin: AdminUser = Depends(require_roles(*READ_ROLES)),
) -> AdminOverviewStats:
    today = date.today()
    soon = today + timedelta(days=30)

    total_opps = db.scalar(select(func.count(Opportunity.id))) or 0
    published_opps = db.scalar(
        select(func.count(Opportunity.id)).where(
            Opportunity.status == OpportunityStatus.PUBLISHED.value
        )
    ) or 0
    pending_approvals = db.scalar(
        select(func.count(Opportunity.id)).where(
            Opportunity.admin_approval_status == AdminApprovalStatus.PENDING.value
        )
    ) or 0
    discovered_opps = db.scalar(
        select(func.count(Opportunity.id)).where(
            Opportunity.status == OpportunityStatus.DISCOVERED.value
        )
    ) or 0
    pending_verification = db.scalar(
        select(func.count(Opportunity.id)).where(
            Opportunity.status == OpportunityStatus.NEEDS_VERIFICATION.value
        )
    ) or 0
    expiring_soon = db.scalar(
        select(func.count(Opportunity.id)).where(
            Opportunity.status == OpportunityStatus.PUBLISHED.value,
            Opportunity.application_deadline >= today,
            Opportunity.application_deadline <= soon,
        )
    ) or 0
    expired_opps = db.scalar(
        select(func.count(Opportunity.id)).where(
            or_(
                Opportunity.status == OpportunityStatus.EXPIRED.value,
                Opportunity.application_deadline < today,
            )
        )
    ) or 0
    total_sources = db.scalar(select(func.count(SourceRegistry.id))) or 0
    active_sources = db.scalar(
        select(func.count(SourceRegistry.id)).where(SourceRegistry.is_active.is_(True))
    ) or 0
    failed_jobs = db.scalar(
        select(func.count(ExtractionJob.id)).where(
            ExtractionJob.status == ExtractionJobStatus.FAILED.value
        )
    ) or 0

    return AdminOverviewStats(
        total_opportunities=total_opps,
        published_opportunities=published_opps,
        pending_approvals=pending_approvals,
        discovered_opportunities=discovered_opps,
        expiring_soon=expiring_soon,
        expired_opportunities=expired_opps,
        active_sources=active_sources,
        total_sources=total_sources,
        failed_jobs=failed_jobs,
        pending_verification_count=pending_verification,
    )


@router.get("/opportunities", response_model=PaginatedResponse[OpportunitySummary])
def admin_list_opportunities(
    q: str | None = Query(default=None, max_length=200),
    status_filter: str | None = Query(default=None, alias="status"),
    approval_status: str | None = Query(default=None),
    source_id: UUID | None = Query(default=None),
    category: str | None = Query(default=None, max_length=150),
    sector: str | None = Query(default=None, max_length=150),
    opportunity_type: str | None = Query(default=None, max_length=60),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _admin: AdminUser = Depends(require_roles(*READ_ROLES)),
) -> PaginatedResponse[OpportunitySummary]:
    stmt = select(Opportunity).options(
        joinedload(Opportunity.organisation),
        joinedload(Opportunity.category),
        joinedload(Opportunity.sector),
    )

    if q and q.strip():
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Opportunity.title.ilike(pattern),
                Opportunity.organisation_name_raw.ilike(pattern),
                Opportunity.short_description.ilike(pattern),
            )
        )
    if status_filter:
        stmt = stmt.where(Opportunity.status == status_filter)
    if approval_status:
        stmt = stmt.where(Opportunity.admin_approval_status == approval_status)
    if source_id:
        stmt = stmt.where(Opportunity.source_id == source_id)
    if category and category.strip():
        cat_val = category.strip()
        stmt = stmt.where(Opportunity.category.has(Category.slug == cat_val))
    if sector and sector.strip():
        sec_val = sector.strip()
        stmt = stmt.where(Opportunity.sector.has(Sector.slug == sec_val))
    if opportunity_type and opportunity_type.strip():
        stmt = stmt.where(Opportunity.opportunity_type == opportunity_type.strip())

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = (
        db.scalars(
            stmt.order_by(Opportunity.updated_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .unique()
        .all()
    )

    return PaginatedResponse(
        items=[serialize_opportunity_summary(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=math.ceil(total / page_size) if total > 0 else 0,
    )


@router.post(
    "/opportunities",
    response_model=AdminOpportunityDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def admin_create_opportunity(
    payload: AdminOpportunityCreate,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_roles(*EDIT_ROLES)),
) -> AdminOpportunityDetailResponse:
    base_slug = _slugify(payload.slug or payload.title)
    slug = _ensure_unique_slug(db, base_slug)

    opp = Opportunity(
        slug=slug,
        title=payload.title.strip(),
        organisation_name_raw=payload.organisation_name_raw,
        organisation_website=payload.organisation_website,
        opportunity_type=payload.opportunity_type,
        category_id=payload.category_id,
        sector_id=payload.sector_id,
        short_description=payload.short_description,
        description=payload.description,
        funding_amount_text=payload.funding_amount_text,
        funding_amount_min=payload.funding_amount_min,
        funding_amount_max=payload.funding_amount_max,
        currency=payload.currency,
        eligible_applicants=payload.eligible_applicants,
        geographic_eligibility=payload.geographic_eligibility,
        state_eligibility=payload.state_eligibility,
        district_eligibility=payload.district_eligibility,
        registration_requirements=payload.registration_requirements,
        required_documents=payload.required_documents,
        opening_date=payload.opening_date,
        application_deadline=payload.application_deadline,
        announcement_date=payload.announcement_date,
        official_application_url=payload.official_application_url,
        original_source_url=payload.original_source_url,
        is_featured=payload.is_featured,
        # Never auto-publish on creation.
        status=OpportunityStatus.NEEDS_VERIFICATION.value,
        admin_approval_status=AdminApprovalStatus.PENDING.value,
    )
    db.add(opp)
    db.flush()

    db.add(
        VerificationRecord(
            opportunity_id=opp.id,
            verifier_type=VerifierType.ADMIN.value,
            verified_by_admin_id=admin.id,
            decision=VerificationDecision.PENDING.value,
            notes="Opportunity created in admin dashboard awaiting verification.",
        )
    )
    log_admin_action(
        db,
        event_type="opportunity_create",
        message=f"Created opportunity '{opp.title}' pending verification.",
        admin_id=admin.id,
        opportunity_id=opp.id,
    )
    db.commit()

    opp = _get_opportunity_or_404(db, opp.id)
    history = db.scalars(
        select(VerificationRecord)
        .where(VerificationRecord.opportunity_id == opp.id)
        .order_by(VerificationRecord.created_at.desc())
    ).all()
    return AdminOpportunityDetailResponse(
        opportunity=serialize_opportunity_detail(opp),
        verification_history=[VerificationRecordRead.model_validate(h) for h in history],
    )


@router.get("/opportunities/{opp_id}", response_model=AdminOpportunityDetailResponse)
def admin_get_opportunity(
    opp_id: UUID,
    db: Session = Depends(get_db),
    _admin: AdminUser = Depends(require_roles(*READ_ROLES)),
) -> AdminOpportunityDetailResponse:
    opp = _get_opportunity_or_404(db, opp_id)
    history = db.scalars(
        select(VerificationRecord)
        .where(VerificationRecord.opportunity_id == opp.id)
        .order_by(VerificationRecord.created_at.desc())
    ).all()
    return AdminOpportunityDetailResponse(
        opportunity=serialize_opportunity_detail(opp),
        verification_history=[VerificationRecordRead.model_validate(h) for h in history],
    )


@router.patch("/opportunities/{opp_id}", response_model=AdminOpportunityDetailResponse)
def admin_update_opportunity(
    opp_id: UUID,
    payload: AdminOpportunityUpdate,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_roles(*EDIT_ROLES)),
) -> AdminOpportunityDetailResponse:
    opp = _get_opportunity_or_404(db, opp_id)
    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(opp, field, value)

    if changes:
        log_admin_action(
            db,
            event_type="opportunity_update",
            message=f"Updated opportunity '{opp.title}'.",
            admin_id=admin.id,
            opportunity_id=opp.id,
            details={"fields": sorted(changes.keys())},
        )
        db.commit()

    opp = _get_opportunity_or_404(db, opp.id)
    history = db.scalars(
        select(VerificationRecord)
        .where(VerificationRecord.opportunity_id == opp.id)
        .order_by(VerificationRecord.created_at.desc())
    ).all()
    return AdminOpportunityDetailResponse(
        opportunity=serialize_opportunity_detail(opp),
        verification_history=[VerificationRecordRead.model_validate(h) for h in history],
    )


@router.post(
    "/opportunities/{opp_id}/approve",
    response_model=AdminOpportunityDetailResponse,
)
def admin_approve_opportunity(
    opp_id: UUID,
    payload: ApprovalActionRequest,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_roles(*REVIEW_ROLES)),
) -> AdminOpportunityDetailResponse:
    opp = _get_opportunity_or_404(db, opp_id)
    opp.admin_approval_status = AdminApprovalStatus.APPROVED.value
    if opp.status != OpportunityStatus.PUBLISHED.value:
        opp.status = OpportunityStatus.APPROVED.value
    opp.last_verified_at = utcnow()

    db.add(
        VerificationRecord(
            opportunity_id=opp.id,
            verifier_type=VerifierType.ADMIN.value,
            verified_by_admin_id=admin.id,
            decision=VerificationDecision.APPROVED.value,
            source_authentic=payload.source_authentic,
            deadline_verified=payload.deadline_verified,
            url_reachable=payload.url_reachable,
            notes=payload.notes or "Approved by administrator.",
        )
    )
    log_admin_action(
        db,
        event_type="opportunity_approve",
        message=f"Approved opportunity '{opp.title}'.",
        admin_id=admin.id,
        opportunity_id=opp.id,
    )
    db.commit()
    return admin_get_opportunity(opp.id, db, admin)


@router.post(
    "/opportunities/{opp_id}/reject",
    response_model=AdminOpportunityDetailResponse,
)
def admin_reject_opportunity(
    opp_id: UUID,
    payload: RejectActionRequest,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_roles(*REVIEW_ROLES)),
) -> AdminOpportunityDetailResponse:
    opp = _get_opportunity_or_404(db, opp_id)
    opp.admin_approval_status = AdminApprovalStatus.REJECTED.value
    opp.status = OpportunityStatus.REJECTED.value
    opp.last_verified_at = utcnow()

    db.add(
        VerificationRecord(
            opportunity_id=opp.id,
            verifier_type=VerifierType.ADMIN.value,
            verified_by_admin_id=admin.id,
            decision=VerificationDecision.REJECTED.value,
            notes=payload.reason.strip(),
        )
    )
    log_admin_action(
        db,
        event_type="opportunity_reject",
        message=f"Rejected opportunity '{opp.title}'.",
        admin_id=admin.id,
        opportunity_id=opp.id,
        details={"reason": payload.reason.strip()},
    )
    db.commit()
    return admin_get_opportunity(opp.id, db, admin)


@router.get("/changes/pending", response_model=list[PendingChangeReviewItem])
def admin_list_pending_changes(
    db: Session = Depends(get_db),
    _admin: AdminUser = Depends(require_roles(*READ_ROLES)),
) -> list[PendingChangeReviewItem]:
    """List all opportunities with unresolved detected announcement changes."""
    records = db.scalars(
        select(VerificationRecord)
        .options(joinedload(VerificationRecord.opportunity))
        .where(VerificationRecord.decision == VerificationDecision.NEEDS_CHANGES.value)
        .order_by(VerificationRecord.created_at.desc())
    ).all()

    items: list[PendingChangeReviewItem] = []
    seen_opp_ids: set[UUID] = set()
    for rec in records:
        if not isinstance(rec.field_diff, dict):
            continue
        if rec.field_diff.get("resolution") in {"approved", "dismissed"}:
            continue
        opp = rec.opportunity
        if opp is None or opp.id in seen_opp_ids:
            continue
        seen_opp_ids.add(opp.id)
        raw_payload = opp.raw_extracted_payload or {}
        inspected_pdfs = (
            raw_payload.get("inspected_pdfs") if isinstance(raw_payload, dict) else []
        ) or []
        items.append(
            PendingChangeReviewItem(
                verification_record_id=rec.id,
                opportunity_id=opp.id,
                opportunity_title=opp.title,
                opportunity_slug=opp.slug,
                opportunity_status=opp.status,
                admin_approval_status=opp.admin_approval_status,
                original_source_url=opp.original_source_url,
                detected_at=rec.created_at,
                notes=rec.notes,
                field_diff=rec.field_diff,
                original_values={
                    "application_deadline": opp.application_deadline.isoformat()
                    if opp.application_deadline
                    else None,
                    "opening_date": opp.opening_date.isoformat()
                    if opp.opening_date
                    else None,
                    "announcement_date": opp.announcement_date.isoformat()
                    if opp.announcement_date
                    else None,
                    "eligible_applicants": opp.eligible_applicants,
                    "funding_amount_text": opp.funding_amount_text,
                    "registration_requirements": opp.registration_requirements,
                    "short_description": opp.short_description,
                    "inspected_pdfs": inspected_pdfs,
                },
            )
        )
    return items


@router.post(
    "/opportunities/{opp_id}/approve-change",
    response_model=AdminOpportunityDetailResponse,
)
def admin_approve_opportunity_change(
    opp_id: UUID,
    payload: ApprovalActionRequest,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_roles(*REVIEW_ROLES)),
) -> AdminOpportunityDetailResponse:
    """Explicitly approve and apply the latest pending detected announcement change."""
    opp = _get_opportunity_or_404(db, opp_id)
    pending = db.scalar(
        select(VerificationRecord)
        .where(
            VerificationRecord.opportunity_id == opp.id,
            VerificationRecord.decision == VerificationDecision.NEEDS_CHANGES.value,
        )
        .order_by(VerificationRecord.created_at.desc())
    )
    if pending is None or not isinstance(pending.field_diff, dict):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No pending detected change found for this opportunity.",
        )

    diff = dict(pending.field_diff)
    if diff.get("resolution") in {"approved", "dismissed"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Detected change has already been resolved.",
        )

    proposed = diff.get("proposed_values") or {}
    if isinstance(proposed, dict):
        for date_field in ("application_deadline", "opening_date", "announcement_date"):
            if proposed.get(date_field):
                setattr(opp, date_field, date.fromisoformat(str(proposed[date_field])))
        for text_field in (
            "eligible_applicants",
            "funding_amount_text",
            "registration_requirements",
            "short_description",
        ):
            if text_field in proposed and proposed[text_field] is not None:
                setattr(opp, text_field, str(proposed[text_field]))

    if diff.get("new_content_hash"):
        opp.content_hash = str(diff["new_content_hash"])

    if diff.get("new_pdf_links"):
        raw = dict(opp.raw_extracted_payload or {})
        existing_pdfs = list(raw.get("inspected_pdfs") or [])
        for link in diff["new_pdf_links"]:
            if link not in existing_pdfs:
                existing_pdfs.append(link)
        raw["inspected_pdfs"] = existing_pdfs
        opp.raw_extracted_payload = raw

    opp.last_verified_at = utcnow()
    diff["resolution"] = "approved"
    diff["resolved_at"] = utcnow().isoformat()
    pending.field_diff = diff

    db.add(
        VerificationRecord(
            opportunity_id=opp.id,
            verifier_type=VerifierType.ADMIN.value,
            verified_by_admin_id=admin.id,
            decision=VerificationDecision.APPROVED.value,
            source_authentic=payload.source_authentic,
            deadline_verified=payload.deadline_verified,
            url_reachable=payload.url_reachable,
            notes=payload.notes or f"Approved detected changes: {diff.get('summary', '')}",
            field_diff={"approved_record_id": str(pending.id), "changed_fields": diff.get("changed_fields", [])},
        )
    )
    log_admin_action(
        db,
        event_type="opportunity_change_approved",
        message=f"Approved detected announcement changes for '{opp.title}'.",
        admin_id=admin.id,
        opportunity_id=opp.id,
        details={"changed_fields": diff.get("changed_fields", [])},
    )
    db.commit()
    return admin_get_opportunity(opp.id, db, admin)


@router.post(
    "/opportunities/{opp_id}/dismiss-change",
    response_model=AdminOpportunityDetailResponse,
)
def admin_dismiss_opportunity_change(
    opp_id: UUID,
    payload: RejectActionRequest,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_roles(*REVIEW_ROLES)),
) -> AdminOpportunityDetailResponse:
    """Dismiss a detected announcement change while keeping the original record untouched."""
    opp = _get_opportunity_or_404(db, opp_id)
    pending = db.scalar(
        select(VerificationRecord)
        .where(
            VerificationRecord.opportunity_id == opp.id,
            VerificationRecord.decision == VerificationDecision.NEEDS_CHANGES.value,
        )
        .order_by(VerificationRecord.created_at.desc())
    )
    if pending is None or not isinstance(pending.field_diff, dict):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No pending detected change found for this opportunity.",
        )

    diff = dict(pending.field_diff)
    if diff.get("resolution") in {"approved", "dismissed"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Detected change has already been resolved.",
        )

    diff["resolution"] = "dismissed"
    diff["resolved_at"] = utcnow().isoformat()
    diff["dismiss_reason"] = payload.reason.strip()
    pending.field_diff = diff

    db.add(
        VerificationRecord(
            opportunity_id=opp.id,
            verifier_type=VerifierType.ADMIN.value,
            verified_by_admin_id=admin.id,
            decision=VerificationDecision.REJECTED.value,
            notes=f"Dismissed detected change: {payload.reason.strip()}",
            field_diff={"dismissed_record_id": str(pending.id), "reason": payload.reason.strip()},
        )
    )
    log_admin_action(
        db,
        event_type="opportunity_change_dismissed",
        message=f"Dismissed detected announcement changes for '{opp.title}'.",
        admin_id=admin.id,
        opportunity_id=opp.id,
        details={"reason": payload.reason.strip()},
    )
    db.commit()
    return admin_get_opportunity(opp.id, db, admin)


@router.post(
    "/opportunities/{opp_id}/publish",
    response_model=AdminOpportunityDetailResponse,
)
def admin_publish_opportunity(
    opp_id: UUID,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_roles(*EDIT_ROLES)),
) -> AdminOpportunityDetailResponse:
    opp = _get_opportunity_or_404(db, opp_id)
    if opp.admin_approval_status != AdminApprovalStatus.APPROVED.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Opportunity must be approved before it can be published.",
        )

    opp.status = OpportunityStatus.PUBLISHED.value
    opp.published_at = opp.published_at or utcnow()
    log_admin_action(
        db,
        event_type="opportunity_publish",
        message=f"Published opportunity '{opp.title}'.",
        admin_id=admin.id,
        opportunity_id=opp.id,
    )
    db.commit()
    return admin_get_opportunity(opp.id, db, admin)


@router.post(
    "/opportunities/{opp_id}/unpublish",
    response_model=AdminOpportunityDetailResponse,
)
def admin_unpublish_opportunity(
    opp_id: UUID,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_roles(*EDIT_ROLES)),
) -> AdminOpportunityDetailResponse:
    opp = _get_opportunity_or_404(db, opp_id)
    if opp.status != OpportunityStatus.PUBLISHED.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only published opportunities can be unpublished.",
        )

    opp.status = OpportunityStatus.APPROVED.value
    log_admin_action(
        db,
        event_type="opportunity_unpublish",
        message=f"Unpublished opportunity '{opp.title}'.",
        admin_id=admin.id,
        opportunity_id=opp.id,
    )
    db.commit()
    return admin_get_opportunity(opp.id, db, admin)


# --- Source Registry ---


@router.get("/sources", response_model=list[SourceRegistryRead])
def admin_list_sources(
    db: Session = Depends(get_db),
    _admin: AdminUser = Depends(require_roles(*READ_ROLES)),
) -> list[SourceRegistryRead]:
    rows = db.scalars(
        select(SourceRegistry).order_by(SourceRegistry.source_name.asc())
    ).all()
    return [SourceRegistryRead.model_validate(r) for r in rows]


@router.post(
    "/sources",
    response_model=SourceRegistryRead,
    status_code=status.HTTP_201_CREATED,
)
def admin_create_source(
    payload: SourceCreateRequest,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_roles(*EDIT_ROLES)),
) -> SourceRegistryRead:
    existing = db.scalar(
        select(SourceRegistry).where(SourceRegistry.source_url == payload.source_url.strip())
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A source with this URL is already registered.",
        )

    source = SourceRegistry(
        source_name=payload.source_name.strip(),
        source_url=payload.source_url.strip(),
        source_type=payload.source_type,
        monitoring_method=payload.monitoring_method,
        monitoring_frequency_minutes=payload.monitoring_frequency_minutes,
        is_active=payload.is_active,
        respects_robots_txt=payload.respects_robots_txt,
        monitoring_config=payload.monitoring_config,
        is_trusted_source=False,
        auto_publish_eligible=False,
    )
    db.add(source)
    db.flush()
    log_admin_action(
        db,
        event_type="source_create",
        message=f"Registered source '{source.source_name}'.",
        admin_id=admin.id,
        source_id=source.id,
    )
    db.commit()
    db.refresh(source)
    return SourceRegistryRead.model_validate(source)


@router.get("/sources/{source_id}", response_model=SourceRegistryDetail)
def admin_get_source(
    source_id: UUID,
    db: Session = Depends(get_db),
    _admin: AdminUser = Depends(require_roles(*READ_ROLES)),
) -> SourceRegistryDetail:
    source = db.scalar(select(SourceRegistry).where(SourceRegistry.id == source_id))
    if source is None:
        raise HTTPException(status_code=404, detail="Source not found.")
    checks = db.scalars(
        select(SourceCheck)
        .where(SourceCheck.source_id == source.id)
        .order_by(SourceCheck.started_at.desc())
        .limit(20)
    ).all()
    base = SourceRegistryRead.model_validate(source)
    cfg = source.monitoring_config or {}
    raw_change = cfg.get("last_content_change_at") if isinstance(cfg, dict) else None
    if isinstance(raw_change, str):
        try:
            from datetime import datetime as _dt
            base.last_content_change_at = _dt.fromisoformat(raw_change)
        except ValueError:
            base.last_content_change_at = None
    else:
        base.last_content_change_at = raw_change
    base.needs_attention = source.consecutive_failures >= 3
    return SourceRegistryDetail(
        **base.model_dump(),
        recent_checks=[SourceCheckRead.model_validate(c) for c in checks],
    )


@router.patch("/sources/{source_id}", response_model=SourceRegistryRead)
def admin_update_source(
    source_id: UUID,
    payload: SourceUpdateRequest,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_roles(*EDIT_ROLES)),
) -> SourceRegistryRead:
    source = db.scalar(select(SourceRegistry).where(SourceRegistry.id == source_id))
    if source is None:
        raise HTTPException(status_code=404, detail="Source not found.")

    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(source, field, value)

    if changes:
        log_admin_action(
            db,
            event_type="source_update",
            message=f"Updated source '{source.source_name}'.",
            admin_id=admin.id,
            source_id=source.id,
            details={"fields": sorted(changes.keys())},
        )
        db.commit()
        db.refresh(source)

    return SourceRegistryRead.model_validate(source)


# --- Automation Monitoring (Read-only in Stage 3; no scraping/AI yet) ---


@router.get("/automation/overview", response_model=AutomationOverview)
def admin_automation_overview(
    db: Session = Depends(get_db),
    _admin: AdminUser = Depends(require_roles(*READ_ROLES)),
) -> AutomationOverview:
    total_sources = db.scalar(select(func.count(SourceRegistry.id))) or 0
    active_sources = db.scalar(
        select(func.count(SourceRegistry.id)).where(SourceRegistry.is_active.is_(True))
    ) or 0
    queued_jobs = db.scalar(
        select(func.count(ExtractionJob.id)).where(
            ExtractionJob.status == ExtractionJobStatus.QUEUED.value
        )
    ) or 0
    processing_jobs = db.scalar(
        select(func.count(ExtractionJob.id)).where(
            ExtractionJob.status == ExtractionJobStatus.PROCESSING.value
        )
    ) or 0
    completed_jobs = db.scalar(
        select(func.count(ExtractionJob.id)).where(
            ExtractionJob.status == ExtractionJobStatus.COMPLETED.value
        )
    ) or 0
    failed_jobs = db.scalar(
        select(func.count(ExtractionJob.id)).where(
            ExtractionJob.status == ExtractionJobStatus.FAILED.value
        )
    ) or 0
    pending_verification = db.scalar(
        select(func.count(Opportunity.id)).where(
            Opportunity.status == OpportunityStatus.NEEDS_VERIFICATION.value
        )
    ) or 0
    recent_checks = db.scalars(
        select(SourceCheck).order_by(SourceCheck.started_at.desc()).limit(10)
    ).all()

    return AutomationOverview(
        total_sources=total_sources,
        active_sources=active_sources,
        queued_jobs=queued_jobs,
        processing_jobs=processing_jobs,
        completed_jobs=completed_jobs,
        failed_jobs=failed_jobs,
        pending_verification=pending_verification,
        recent_checks=[SourceCheckRead.model_validate(c) for c in recent_checks],
    )


@router.get("/automation/jobs", response_model=list[ExtractionJobRead])
def admin_automation_jobs(
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    _admin: AdminUser = Depends(require_roles(*READ_ROLES)),
) -> list[ExtractionJobRead]:
    stmt = select(ExtractionJob).order_by(ExtractionJob.created_at.desc()).limit(limit)
    if status_filter:
        stmt = stmt.where(ExtractionJob.status == status_filter)
    rows = db.scalars(stmt).all()
    return [ExtractionJobRead.model_validate(r) for r in rows]


@router.get("/automation/logs", response_model=list[AutomationLogRead])
def admin_automation_logs(
    module_name: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    _admin: AdminUser = Depends(require_roles(*READ_ROLES)),
) -> list[AutomationLogRead]:
    stmt = select(AutomationLog).order_by(AutomationLog.created_at.desc()).limit(limit)
    if module_name:
        stmt = stmt.where(AutomationLog.module_name == module_name)
    rows = db.scalars(stmt).all()
    return [AutomationLogRead.model_validate(r) for r in rows]


# --- Admin Users (super_admin only) ---


@router.get("/users", response_model=list[AdminUserRead])
def admin_list_users(
    db: Session = Depends(get_db),
    _admin: AdminUser = Depends(require_roles(*SUPER_ROLES)),
) -> list[AdminUserRead]:
    rows = db.scalars(select(AdminUser).order_by(AdminUser.created_at.asc())).all()
    return [AdminUserRead.model_validate(r) for r in rows]


@router.post(
    "/users",
    response_model=AdminUserRead,
    status_code=status.HTTP_201_CREATED,
)
def admin_create_user(
    payload: AdminUserCreateRequest,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_roles(*SUPER_ROLES)),
) -> AdminUserRead:
    valid_roles = {r.value for r in AdminRole}
    if payload.role not in valid_roles:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Role must be one of: {', '.join(sorted(valid_roles))}",
        )

    email = str(payload.email).strip().lower()
    if db.scalar(select(AdminUser).where(AdminUser.email == email)) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An admin user with this email already exists.",
        )

    user = AdminUser(
        email=email,
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role=payload.role,
        is_active=True,
    )
    db.add(user)
    db.flush()
    log_admin_action(
        db,
        event_type="admin_user_create",
        message=f"Created admin user {user.email} ({user.role}).",
        admin_id=admin.id,
        details={"created_user_id": str(user.id), "role": user.role},
    )
    db.commit()
    db.refresh(user)
    return AdminUserRead.model_validate(user)


@router.patch("/users/{user_id}", response_model=AdminUserRead)
def admin_update_user(
    user_id: UUID,
    payload: AdminUserUpdateRequest,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_roles(*SUPER_ROLES)),
) -> AdminUserRead:
    user = db.scalar(select(AdminUser).where(AdminUser.id == user_id))
    if user is None:
        raise HTTPException(status_code=404, detail="Admin user not found.")

    changes = payload.model_dump(exclude_unset=True)
    if "role" in changes and changes["role"] is not None:
        valid_roles = {r.value for r in AdminRole}
        if changes["role"] not in valid_roles:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Role must be one of: {', '.join(sorted(valid_roles))}",
            )
    if user.id == admin.id and changes.get("is_active") is False:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot deactivate your own account.",
        )

    for field, value in changes.items():
        setattr(user, field, value)

    if changes:
        log_admin_action(
            db,
            event_type="admin_user_update",
            message=f"Updated admin user {user.email}.",
            admin_id=admin.id,
            details={"target_user_id": str(user.id), "fields": sorted(changes.keys())},
        )
        db.commit()
        db.refresh(user)
    return AdminUserRead.model_validate(user)


# --- Safe Read-Only Settings ---


@router.get("/settings", response_model=SafeSettingsRead)
def admin_settings(
    _admin: AdminUser = Depends(get_current_admin),
) -> SafeSettingsRead:
    settings = get_settings()
    secret = settings.secret_key.strip()
    return SafeSettingsRead(
        site_name=settings.site_name,
        environment=settings.environment,
        ai_provider=settings.ai_provider,
        gemini_configured=settings.gemini_configured,
        auto_publish_trusted_sources=settings.auto_publish_trusted_sources,
        worker_respect_robots_txt=settings.worker_respect_robots_txt,
        worker_request_timeout_seconds=settings.worker_request_timeout_seconds,
        worker_rate_limit_delay_seconds=settings.worker_rate_limit_delay_seconds,
        access_token_expire_minutes=settings.access_token_expire_minutes,
        secret_key_configured=bool(secret and not secret.startswith("CHANGE_ME") and len(secret) >= 16),
    )
