"""Scoped workspace membership queries and locking."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import Select, select, tuple_
from sqlalchemy.orm import Session

from backend.app.core.auth import Role
from backend.app.db.models import User, Workspace, WorkspaceMember
from backend.app.schemas.auth import MemberView, WorkspaceView


def lock_workspaces(session: Session, workspace_ids: list[UUID]) -> set[UUID]:
    return set(
        session.scalars(
            select(Workspace.id)
            .where(Workspace.id.in_(workspace_ids))
            .order_by(Workspace.id)
            .with_for_update()
        )
    )


def membership(session: Session, workspace_id: UUID, user_id: UUID) -> WorkspaceMember | None:
    return session.get(WorkspaceMember, (workspace_id, user_id), populate_existing=True)


def active_role(session: Session, workspace_id: UUID, user_id: UUID) -> str | None:
    return session.scalar(
        select(WorkspaceMember.role)
        .join(User, User.id == WorkspaceMember.user_id)
        .where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == user_id,
            User.disabled_at.is_(None),
        )
    )


def memberships_for_user(session: Session, user_id: UUID) -> list[WorkspaceMember]:
    return list(
        session.scalars(
            select(WorkspaceMember)
            .where(WorkspaceMember.user_id == user_id)
            .order_by(WorkspaceMember.workspace_id)
        )
    )


def other_active_admin(session: Session, workspace_id: UUID, excluded_id: UUID) -> bool:
    return (
        session.scalar(
            select(WorkspaceMember.user_id)
            .join(User, User.id == WorkspaceMember.user_id)
            .where(
                WorkspaceMember.workspace_id == workspace_id,
                WorkspaceMember.role == "admin",
                WorkspaceMember.user_id != excluded_id,
                User.disabled_at.is_(None),
            )
            .limit(1)
        )
        is not None
    )


def workspaces_for_user(
    session: Session, user_id: UUID, *, limit: int, before: tuple[datetime, UUID] | None
) -> list[tuple[WorkspaceView, datetime, UUID]]:
    statement = (
        select(Workspace, WorkspaceMember.role)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(WorkspaceMember.user_id == user_id)
    )
    if before is not None:
        statement = statement.where(tuple_(Workspace.created_at, Workspace.id) < before)
    rows = session.execute(
        statement.order_by(Workspace.created_at.desc(), Workspace.id.desc()).limit(limit)
    )
    return [
        (WorkspaceView(id=ws.id, slug=ws.slug, name=ws.name, role=role), ws.created_at, ws.id)
        for ws, role in rows
    ]


def members_in_workspace(
    session: Session,
    workspace_id: UUID,
    *,
    role: Role | None,
    limit: int,
    before: tuple[datetime, UUID] | None,
) -> list[tuple[MemberView, datetime, UUID]]:
    statement: Select[tuple[WorkspaceMember, str]] = (
        select(WorkspaceMember, User.login_name)
        .join(User, User.id == WorkspaceMember.user_id)
        .where(WorkspaceMember.workspace_id == workspace_id)
    )
    if role is not None:
        statement = statement.where(WorkspaceMember.role == role)
    if before is not None:
        statement = statement.where(
            tuple_(WorkspaceMember.created_at, WorkspaceMember.user_id) < before
        )
    rows = session.execute(
        statement.order_by(WorkspaceMember.created_at.desc(), WorkspaceMember.user_id.desc()).limit(
            limit
        )
    )
    return [(member_view(member, name), member.created_at, member.user_id) for member, name in rows]


def member_view(member: WorkspaceMember, login_name: str) -> MemberView:
    return MemberView(
        user_id=member.user_id,
        login_name=login_name,
        role=member.role,
        created_at=member.created_at,
    )
