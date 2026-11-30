"""Utilities for appending audit events inside the caller's transaction."""

from uuid import UUID

from pydantic import JsonValue
from sqlalchemy.orm import Session

from backend.app.db.models import AuditEvent


def append_audit_event(
    session: Session,
    *,
    actor_id: UUID,
    action: str,
    resource_type: str,
    resource_id: UUID,
    request_id: str,
    metadata: dict[str, JsonValue],
) -> None:
    session.add(
        AuditEvent(
            actor_id=actor_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            request_id=request_id,
            event_metadata=metadata,
        )
    )
