"""Workspace lookups used by the request authorization boundary."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.db.models import Workspace

LEGACY_WORKSPACE_ID = UUID("a4fb6ccd-4bd8-4aae-a79d-89e506575011")


def workspace_exists(session: Session, workspace_id: UUID) -> bool:
    return session.scalar(select(Workspace.id).where(Workspace.id == workspace_id)) is not None
