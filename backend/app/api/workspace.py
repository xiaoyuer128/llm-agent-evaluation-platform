"""Resolve workspace membership and scope business permissions in one dependency."""

from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Header, Request
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException

from backend.app.api.security import (
    AppSettings,
    Database,
    Principal,
    SignedIn,
    get_request_identity,
)
from backend.app.db.members import active_role
from backend.app.db.workspaces import workspace_exists
from backend.app.domain.auth import SessionIdentity


@dataclass(frozen=True)
class WorkspaceContext:
    workspace_id: UUID
    principal: Principal


WorkspaceID = Annotated[UUID, Header(alias="X-Workspace-ID")]


def get_authorized_workspace_id(settings: AppSettings) -> UUID | None:
    return settings.dev_auth_workspace_id if settings.app_env in {"local", "test"} else None


def _check_workspace_header(request: Request) -> None:
    if len(request.headers.getlist("X-Workspace-ID")) != 1:
        raise HTTPException(status_code=422)


def _session_context(
    session: Session, identity: SessionIdentity, workspace_id: UUID
) -> WorkspaceContext:
    with session.begin():
        role = active_role(session, workspace_id, identity.user_id)
    if role not in {"viewer", "operator", "admin"}:
        raise HTTPException(status_code=404)
    return WorkspaceContext(workspace_id, Principal(identity.user_id, role, "user"))


def get_workspace_context(
    request: Request,
    identity: Annotated[Principal | SessionIdentity, Depends(get_request_identity)],
    authorized_id: Annotated[UUID | None, Depends(get_authorized_workspace_id)],
    session: Database,
    workspace_id: WorkspaceID,
) -> WorkspaceContext:
    _check_workspace_header(request)
    if isinstance(identity, SessionIdentity):
        return _session_context(session, identity, workspace_id)
    if workspace_id != authorized_id:
        raise HTTPException(status_code=404)
    with session.begin():
        if not workspace_exists(session, workspace_id):
            raise HTTPException(status_code=404)
    return WorkspaceContext(workspace_id, identity)


ScopedWorkspace = Annotated[WorkspaceContext, Depends(get_workspace_context)]


def require_workspace_operator(scope: ScopedWorkspace) -> WorkspaceContext:
    if scope.principal.role not in {"operator", "admin"}:
        raise HTTPException(status_code=403)
    return scope


def _require_admin(scope: WorkspaceContext) -> WorkspaceContext:
    if scope.principal.role != "admin":
        raise HTTPException(status_code=403)
    return scope


def require_workspace_admin(scope: ScopedWorkspace) -> WorkspaceContext:
    return _require_admin(scope)


def require_member_admin(
    request: Request,
    identity: SignedIn,
    session: Database,
    workspace_id: WorkspaceID,
) -> WorkspaceContext:
    _check_workspace_header(request)
    return _require_admin(_session_context(session, identity, workspace_id))


OperatorWorkspace = Annotated[WorkspaceContext, Depends(require_workspace_operator)]
AdminWorkspace = Annotated[WorkspaceContext, Depends(require_workspace_admin)]
MemberAdminWorkspace = Annotated[WorkspaceContext, Depends(require_member_admin)]
