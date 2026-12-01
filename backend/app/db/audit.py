"""Utilities for appending audit events inside the caller's transaction."""

from typing import Literal
from uuid import UUID

from pydantic import JsonValue
from sqlalchemy.orm import Session

from backend.app.db.models import AuditEvent

type ActorKind = Literal["user", "dev_bearer"]


def append_audit_event(
    session: Session,
    *,
    workspace_id: UUID,
    actor_id: UUID,
    actor_kind: ActorKind,
    action: str,
    resource_type: str,
    resource_id: UUID,
    request_id: str,
    metadata: dict[str, JsonValue],
) -> None:
    session.add(
        AuditEvent(
            workspace_id=workspace_id,
            actor_id=actor_id,
            actor_kind=actor_kind,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            request_id=request_id,
            event_metadata=metadata,
        )
    )
