"""Public contact form submission endpoint and admin review endpoints."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.database import get_db
from app.core.rate_limit import check_rate_limit
from app.models.automation import AdminUser
from app.models.contact import ContactSubmission
from app.models.enums import AdminRole
from app.services.audit_service import log_admin_action

router = APIRouter(tags=["Contact"])

READ_ROLES = (
    AdminRole.SUPER_ADMIN.value,
    AdminRole.EDITOR.value,
    AdminRole.REVIEWER.value,
    AdminRole.VIEWER.value,
)
EDIT_ROLES = (
    AdminRole.SUPER_ADMIN.value,
    AdminRole.EDITOR.value,
)


class ContactCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    subject: str = Field(min_length=3, max_length=255)
    message: str = Field(min_length=10, max_length=4000)
    # Hidden honeypot spam trap — must remain empty for legitimate submissions.
    website: str = Field(default="", max_length=255)


class ContactRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    email: str
    subject: str
    message: str
    status: str
    created_at: datetime


class ContactStatusUpdate(BaseModel):
    status: str = Field(pattern="^(new|reviewed|resolved)$")


@router.post("/contact", response_model=ContactRead, status_code=status.HTTP_201_CREATED)
def submit_contact_form(
    payload: ContactCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> ContactRead:
    if payload.website.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid form submission.",
        )
    check_rate_limit(request, scope="contact_submit", max_requests=5, window_seconds=60)

    row = ContactSubmission(
        name=payload.name.strip(),
        email=str(payload.email).strip().lower(),
        subject=payload.subject.strip(),
        message=payload.message.strip(),
        status="new",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return ContactRead.model_validate(row)


@router.get("/admin/contacts", response_model=list[ContactRead])
def admin_list_contacts(
    db: Session = Depends(get_db),
    _admin: AdminUser = Depends(require_roles(*READ_ROLES)),
) -> list[ContactRead]:
    rows = db.scalars(
        select(ContactSubmission).order_by(ContactSubmission.created_at.desc()).limit(200)
    ).all()
    return [ContactRead.model_validate(r) for r in rows]


@router.patch("/admin/contacts/{contact_id}", response_model=ContactRead)
def admin_update_contact_status(
    contact_id: UUID,
    payload: ContactStatusUpdate,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(require_roles(*EDIT_ROLES)),
) -> ContactRead:
    row = db.scalar(select(ContactSubmission).where(ContactSubmission.id == contact_id))
    if row is None:
        raise HTTPException(status_code=404, detail="Contact submission not found.")
    row.status = payload.status
    log_admin_action(
        db,
        event_type="contact_status_update",
        message=f"Marked contact submission '{row.subject}' as {payload.status}.",
        admin_id=admin.id,
    )
    db.commit()
    db.refresh(row)
    return ContactRead.model_validate(row)
