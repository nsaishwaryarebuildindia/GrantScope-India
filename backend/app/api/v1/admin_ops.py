"""Phase 1/3/6/8 admin operations: manual source checks, doc ingestion, corrections, NGO list, notifications."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import require_roles
from app.automation.locks import acquire_distributed_lock, release_distributed_lock
from app.automation.runner import ingest_document_into_pipeline, run_source_check
from app.automation.scheduler import (
    acquire_source_lock,
    release_source_lock,
    run_due_sources_once,
    scheduler,
)
from app.automation.security import UnsafeURLError
from app.core.database import get_db, utcnow
from app.models.automation import AdminUser, VerificationRecord
from app.models.enums import (
    AdminApprovalStatus,
    AdminRole,
    OpportunityStatus,
    VerificationDecision,
    VerifierType,
)
from app.models.ngo import NGODocument, NGOProfile, NGOUser, Notification
from app.models.opportunity import Opportunity
from app.models.source import SourceRegistry
from app.services.audit_service import log_admin_action
from app.services.notification_service import get_notification_provider
from app.services.storage_service import (
    DOC_TYPE_TO_PROFILE_FLAG,
    StorageError,
    StorageNotConfiguredError,
    get_storage_backend,
)
from app.core.config import get_settings

router = APIRouter(prefix="/admin", tags=["Admin Operations"])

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


class CorrectionsRequest(BaseModel):
    notes: str = Field(min_length=3, max_length=1000)


class IngestHtmlRequest(BaseModel):
    url: str = Field(min_length=8)
    html: str = Field(min_length=10)
    source_id: UUID | None = None


class BroadcastNotificationRequest(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    message: str = Field(min_length=5, max_length=2000)
    category: str = Field(default="announcement")


@router.post("/sources/{source_id}/run")
def trigger_source_check(
    source_id: UUID,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_roles(*EDIT_ROLES)),
):
    """Manually trigger an SSRF-safe, robots-aware check on a registered source."""
    source = db.scalar(select(SourceRegistry).where(SourceRegistry.id == source_id))
    if source is None:
        raise HTTPException(status_code=404, detail="Source not found.")
    if not source.is_active:
        raise HTTPException(
            status_code=400,
            detail="Source is paused. Activate it before running a manual check.",
        )

    dist_lock = acquire_distributed_lock(f"source:{source.id}", ttl_seconds=300)
    if dist_lock is None:
        raise HTTPException(
            status_code=409,
            detail="A monitoring check is already running for this source.",
        )
    if not acquire_source_lock(source.id):
        release_distributed_lock(dist_lock)
        raise HTTPException(
            status_code=409,
            detail="A monitoring check is already running for this source.",
        )
    try:
        check = run_source_check(db, source)
    finally:
        release_source_lock(source.id)
        release_distributed_lock(dist_lock)
    log_admin_action(
        db,
        event_type="source_manual_check",
        message=f"Triggered manual check for '{source.source_name}' -> {check.status}.",
        admin_id=admin.id,
        source_id=source.id,
    )
    db.commit()
    return {
        "check_id": str(check.id),
        "status": check.status,
        "http_status": check.http_status,
        "items_discovered": check.items_discovered,
        "items_new": check.items_new,
        "error_message": check.error_message,
    }


@router.delete("/sources/{source_id}")
def admin_delete_source(
    source_id: UUID,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_roles(*EDIT_ROLES)),
):
    """Delete a registered source and record an audit log."""
    source = db.scalar(select(SourceRegistry).where(SourceRegistry.id == source_id))
    if source is None:
        raise HTTPException(status_code=404, detail="Source not found.")
    name = source.source_name
    db.delete(source)
    log_admin_action(
        db,
        event_type="source_delete",
        message=f"Deleted source '{name}'.",
        admin_id=admin.id,
    )
    db.commit()
    return {"status": "deleted", "source_id": str(source_id)}


@router.get("/automation/scheduler/status")
def admin_scheduler_status(
    _admin: AdminUser = Depends(require_roles(*READ_ROLES)),
):
    return scheduler.status()


@router.post("/automation/scheduler/run-due")
def admin_scheduler_run_due(
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_roles(*EDIT_ROLES)),
):
    summary = run_due_sources_once(db)
    log_admin_action(
        db,
        event_type="scheduler_manual_run_due",
        message=f"Manually ran due sources: {summary['checked_count']} checked.",
        admin_id=admin.id,
        details=summary,
    )
    db.commit()
    return summary


@router.post("/automation/ingest-html")
def ingest_html_endpoint(
    payload: IngestHtmlRequest,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_roles(*EDIT_ROLES)),
):
    """Run real HTML extraction, hashing, dedup, AI analysis & draft staging locally."""
    source = None
    if payload.source_id:
        source = db.scalar(select(SourceRegistry).where(SourceRegistry.id == payload.source_id))
    try:
        result = ingest_document_into_pipeline(
            db,
            source=source,
            url=payload.url,
            content_type="text/html",
            raw_content=payload.html,
        )
    except UnsafeURLError as exc:
        raise HTTPException(status_code=400, detail=f"Blocked by SSRF policy: {exc}") from exc

    log_admin_action(
        db,
        event_type="manual_html_ingest",
        message=f"Manual HTML ingestion for {payload.url} -> {result.get('status')}.",
        admin_id=admin.id,
    )
    db.commit()
    return result


@router.post("/automation/ingest-pdf")
async def ingest_pdf_endpoint(
    url: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_roles(*EDIT_ROLES)),
):
    """Validate uploaded PDF and run real PDF text extraction + AI analysis + staging."""
    if not (file.filename or "").lower().endswith(".pdf") and (file.content_type or "") != "application/pdf":
        raise HTTPException(status_code=400, detail="Only PDF files are permitted.")
    pdf_bytes = await file.read()
    if len(pdf_bytes) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="PDF file exceeds 10 MB limit.")

    try:
        result = ingest_document_into_pipeline(
            db,
            source=None,
            url=url,
            content_type="application/pdf",
            raw_content=pdf_bytes,
        )
    except UnsafeURLError as exc:
        raise HTTPException(status_code=400, detail=f"Blocked by SSRF policy: {exc}") from exc

    log_admin_action(
        db,
        event_type="manual_pdf_ingest",
        message=f"Manual PDF ingestion for {url} -> {result.get('status')}.",
        admin_id=admin.id,
    )
    db.commit()
    return result


@router.post("/opportunities/{opp_id}/request-corrections")
def request_corrections(
    opp_id: UUID,
    payload: CorrectionsRequest,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_roles(*REVIEW_ROLES)),
):
    """Flag an opportunity as needing corrections prior to approval."""
    opp = db.scalar(select(Opportunity).where(Opportunity.id == opp_id))
    if opp is None:
        raise HTTPException(status_code=404, detail="Opportunity not found.")

    opp.admin_approval_status = AdminApprovalStatus.CHANGES_REQUESTED.value
    opp.status = OpportunityStatus.NEEDS_VERIFICATION.value
    opp.last_verified_at = utcnow()
    db.add(
        VerificationRecord(
            opportunity_id=opp.id,
            verifier_type=VerifierType.ADMIN.value,
            verified_by_admin_id=admin.id,
            decision=VerificationDecision.NEEDS_CHANGES.value,
            notes=payload.notes.strip(),
        )
    )
    log_admin_action(
        db,
        event_type="opportunity_request_corrections",
        message=f"Requested corrections for '{opp.title}'.",
        admin_id=admin.id,
        opportunity_id=opp.id,
    )
    db.commit()
    return {"status": "changes_requested", "opportunity_id": str(opp.id)}


@router.get("/ngos")
def admin_list_ngos(
    db: Session = Depends(get_db),
    _admin: AdminUser = Depends(require_roles(*READ_ROLES)),
):
    rows = (
        db.scalars(
            select(NGOUser)
            .options(joinedload(NGOUser.profile))
            .order_by(NGOUser.created_at.desc())
            .limit(100)
        )
        .unique()
        .all()
    )
    return [
        {
            "id": str(u.id),
            "email": u.email,
            "full_name": u.full_name,
            "is_active": u.is_active,
            "organisation_name": u.profile.organisation_name if u.profile else None,
            "state": u.profile.state if u.profile else None,
            "has_12a": u.profile.has_12a if u.profile else False,
            "has_80g": u.profile.has_80g if u.profile else False,
            "has_csr1": u.profile.has_csr1 if u.profile else False,
            "has_fcra": u.profile.has_fcra if u.profile else False,
            "created_at": u.created_at.isoformat(),
        }
        for u in rows
    ]


@router.get("/notifications")
def admin_list_notifications(
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_roles(*READ_ROLES)),
):
    rows = db.scalars(
        select(Notification)
        .where(Notification.recipient_type == "admin")
        .order_by(Notification.delivered_at.desc())
        .limit(50)
    ).all()
    return [
        {
            "id": str(r.id),
            "category": r.category,
            "title": r.title,
            "message": r.message,
            "delivery_status": r.delivery_status,
            "is_read": r.is_read,
            "delivered_at": r.delivered_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/notifications/broadcast")
def admin_broadcast_announcement(
    payload: BroadcastNotificationRequest,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_roles(*EDIT_ROLES)),
):
    """Send an in-app announcement to all active NGO users using the mock provider."""
    provider = get_notification_provider()
    ngos = db.scalars(select(NGOUser).where(NGOUser.is_active.is_(True))).all()
    for u in ngos:
        provider.send(
            db,
            recipient_type="ngo",
            recipient_id=u.id,
            category=payload.category,
            title=payload.title,
            message=payload.message,
            channel="in_app",
        )
    log_admin_action(
        db,
        event_type="notification_broadcast",
        message=f"Broadcast '{payload.title}' to {len(ngos)} active NGO account(s).",
        admin_id=admin.id,
    )
    db.commit()
    return {"recipients_notified": len(ngos), "provider": provider.provider_name}


# --- Admin NGO Document Review (Private Storage) ---


class AdminDocumentReviewRequest(BaseModel):
    decision: str = Field(pattern="^(verified|rejected)$")
    rejection_reason: str | None = Field(default=None, max_length=1000)


@router.get("/ngos/{ngo_user_id}/documents")
def admin_list_ngo_documents(
    ngo_user_id: UUID,
    db: Session = Depends(get_db),
    _admin: AdminUser = Depends(require_roles(*READ_ROLES)),
):
    rows = db.scalars(
        select(NGODocument)
        .where(NGODocument.ngo_user_id == ngo_user_id)
        .order_by(NGODocument.document_type.asc())
    ).all()
    return [
        {
            "id": str(r.id),
            "ngo_user_id": str(r.ngo_user_id),
            "document_type": r.document_type,
            "original_filename": r.original_filename,
            "content_type": r.content_type,
            "file_size_bytes": r.file_size_bytes,
            "sha256_checksum": r.sha256_checksum,
            "security_scan_status": r.security_scan_status,
            "verification_status": r.verification_status,
            "verified_at": r.verified_at.isoformat() if r.verified_at else None,
            "rejection_reason": r.rejection_reason,
            "created_at": r.created_at.isoformat(),
            "updated_at": r.updated_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/ngos/documents/{doc_id}/download-url")
def admin_get_ngo_document_download_url(
    doc_id: UUID,
    db: Session = Depends(get_db),
    _admin: AdminUser = Depends(require_roles(*REVIEW_ROLES)),
):
    doc = db.scalar(select(NGODocument).where(NGODocument.id == doc_id))
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found.")

    settings = get_settings()
    try:
        storage = get_storage_backend()
        url = storage.generate_download_url(
            doc.object_key,
            filename=doc.original_filename,
            content_type=doc.content_type,
            expires_in=settings.storage_presign_ttl_seconds,
        )
    except (StorageNotConfiguredError, StorageError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    return {
        "download_url": url,
        "expires_in_seconds": settings.storage_presign_ttl_seconds,
        "filename": doc.original_filename,
        "content_type": doc.content_type,
    }


@router.post("/ngos/documents/{doc_id}/review")
def admin_review_ngo_document(
    doc_id: UUID,
    payload: AdminDocumentReviewRequest,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_roles(*REVIEW_ROLES)),
):
    doc = db.scalar(select(NGODocument).where(NGODocument.id == doc_id))
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found.")

    if payload.decision == "rejected":
        reason = (payload.rejection_reason or "").strip()
        if len(reason) < 3:
            raise HTTPException(
                status_code=400,
                detail="A rejection reason of at least 3 characters is required.",
            )
        doc.verification_status = "rejected"
        doc.verified_by_admin_id = admin.id
        doc.verified_at = utcnow()
        doc.rejection_reason = reason

        # Notify NGO in-app only (no automatic bulk email).
        db.add(
            Notification(
                recipient_type="ngo",
                recipient_id=doc.ngo_user_id,
                category="document_review",
                title=f"Document rejected: {doc.document_type.upper()}",
                message=f"Your uploaded {doc.document_type.upper()} document was rejected: {reason}",
                channel="in_app",
                delivery_status="delivered",
                is_read=False,
                delivered_at=utcnow(),
            )
        )
    else:
        doc.verification_status = "verified"
        doc.verified_by_admin_id = admin.id
        doc.verified_at = utcnow()
        doc.rejection_reason = None

        profile = db.scalar(
            select(NGOProfile).where(NGOProfile.ngo_user_id == doc.ngo_user_id)
        )
        flag = DOC_TYPE_TO_PROFILE_FLAG.get(doc.document_type)
        if profile is not None and flag:
            setattr(profile, flag, True)

    log_admin_action(
        db,
        event_type=f"ngo_document_{payload.decision}",
        message=f"Marked NGO document {doc.document_type.upper()} ({doc.id}) as {payload.decision}.",
        admin_id=admin.id,
        details={
            "document_id": str(doc.id),
            "ngo_user_id": str(doc.ngo_user_id),
            "document_type": doc.document_type,
            "decision": payload.decision,
            "rejection_reason": doc.rejection_reason,
        },
    )
    db.commit()
    db.refresh(doc)
    return {
        "id": str(doc.id),
        "document_type": doc.document_type,
        "verification_status": doc.verification_status,
        "verified_at": doc.verified_at.isoformat() if doc.verified_at else None,
        "rejection_reason": doc.rejection_reason,
    }
