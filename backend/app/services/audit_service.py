"""Structured audit logging helper for administrative actions."""

from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.automation import AutomationLog
from app.models.enums import LogLevel


def log_admin_action(
    db: Session,
    *,
    event_type: str,
    message: str,
    admin_id: UUID | None = None,
    source_id: UUID | None = None,
    opportunity_id: UUID | None = None,
    level: str = LogLevel.INFO.value,
    details: dict[str, Any] | None = None,
) -> None:
    payload = dict(details or {})
    if admin_id is not None:
        payload["admin_id"] = str(admin_id)
    db.add(
        AutomationLog(
            module_name="admin_audit",
            level=level,
            event_type=event_type,
            message=message,
            source_id=source_id,
            opportunity_id=opportunity_id,
            details=payload,
        )
    )
