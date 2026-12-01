"""Require an authorized, explicitly selected workspace for resource routes."""

from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Header, Request
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException

from backend.app.api.security import Principal, get_app_settings, get_current_principal
from backend.app.core.settings import Settings
from backend.app.db.session import get_db_session
from backend.app.db.workspaces import workspace_exists


@dataclass(frozen=True)
class WorkspaceContext:
    workspace_id: UUID
    principal: Principal


def get_authorized_workspace_id(settings: Annotated[Settings, Depends(get_app_settings)]) -> UUID:
    if settings.app_env not in {"local", "test"} or settings.dev_auth_workspace_id is None:
        raise HTTPException(status_code=404)
    return settings.dev_auth_workspace_id


def get_workspace_context(
    request: Request,
    principal: Annotated[Principal, Depends(get_current_principal)],
    authorized_id: Annotated[UUID, Depends(get_authorized_workspace_id)],
    session: Annotated[Session, Depends(get_db_session)],
    workspace_id: Annotated[UUID, Header(alias="X-Workspace-ID")],
) -> WorkspaceContext:
    if len(request.headers.getlist("X-Workspace-ID")) != 1:
        raise HTTPException(status_code=422)
    if workspace_id != authorized_id:
        raise HTTPException(status_code=404)
    # End the lookup transaction before starting a resource unit of work.
    with session.begin():
        if not workspace_exists(session, workspace_id):
            raise HTTPException(status_code=404)
    return WorkspaceContext(workspace_id, principal)


ScopedWorkspace = Annotated[WorkspaceContext, Depends(get_workspace_context)]
