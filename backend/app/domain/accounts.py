"""Transactional workspace authorization, membership changes and account administration."""

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.core.auth import Role, hash_password, normalize_login_name, verify_password
from backend.app.db import auth as auth_repo
from backend.app.db import members as repo
from backend.app.db.audit import append_audit_event
from backend.app.db.models import AuditEvent, User, WorkspaceMember
from backend.app.domain.auth import AuthError, SessionIdentity
from backend.app.domain.cursors import decode_cursor, encode_cursor
from backend.app.schemas.auth import MemberView, WorkspaceView
from backend.app.schemas.datasets import Page

type AccountAction = Literal["disable", "enable", "revoke_sessions"]


def _page_position(key: str, binding: tuple, cursor: str | None) -> tuple[datetime, UUID] | None:
    if cursor is None:
        return None
    try:
        raw_time, raw_id = decode_cursor(key, binding, cursor)
        when = datetime.fromisoformat(raw_time)
        if when.tzinfo is None:
            raise ValueError
        return when, UUID(raw_id)
    except (ValueError, TypeError, AttributeError):
        raise AuthError("INVALID_CURSOR") from None


def _page[T](rows: list[tuple[T, datetime, UUID]], limit: int, key: str, binding: tuple) -> Page[T]:
    cursor = None
    if len(rows) > limit:
        _, when, row_id = rows[limit - 1]
        cursor = encode_cursor(key, binding, [when.astimezone(UTC).isoformat(), str(row_id)])
    return Page(items=[item for item, _, _ in rows[:limit]], next_cursor=cursor)


def list_workspaces(
    session: Session,
    actor: SessionIdentity,
    key: str,
    limit: int,
    cursor: str | None,
) -> Page[WorkspaceView]:
    binding = ("workspaces", str(actor.user_id), "current-memberships", "created_at:id:desc")
    before = _page_position(key, binding, cursor)
    with session.begin():
        rows = repo.workspaces_for_user(session, actor.user_id, limit=limit + 1, before=before)
    return _page(rows, limit, key, binding)


def list_members(
    session: Session,
    actor: SessionIdentity,
    workspace_id: UUID,
    key: str,
    *,
    role: Role | None,
    limit: int,
    cursor: str | None,
) -> Page[MemberView]:
    binding = (
        "workspace-members",
        str(actor.user_id),
        str(workspace_id),
        role,
        "created_at:user_id:desc",
    )
    before = _page_position(key, binding, cursor)
    with session.begin():
        _require_admin(session, workspace_id, actor.user_id)
        rows = repo.members_in_workspace(
            session, workspace_id, role=role, limit=limit + 1, before=before
        )
    return _page(rows, limit, key, binding)


def _require_admin(session: Session, workspace_id: UUID, actor_id: UUID) -> None:
    role = repo.active_role(session, workspace_id, actor_id)
    if role is None:
        raise AuthError("RESOURCE_NOT_FOUND")
    if role != "admin":
        raise AuthError("FORBIDDEN")


def _require_other_admin(session: Session, workspace_id: UUID, target_id: UUID) -> None:
    if not repo.other_active_admin(session, workspace_id, target_id):
        raise AuthError("LAST_ADMIN")


def change_member(
    session: Session,
    actor: SessionIdentity,
    workspace_id: UUID,
    target_id: UUID,
    role: Role | None,
    *,
    request_id: str,
) -> MemberView | None:
    with session.begin():
        # All mutations lock existing users first, then workspaces. The target lock
        # serializes membership changes with platform-wide account changes.
        users = auth_repo.lock_users(session, actor.user_id, target_id)
        repo.lock_workspaces(session, [workspace_id])
        if not auth_repo.session_is_active(session, actor.session_id, actor.user_id):
            raise AuthError("INVALID_TOKEN")
        _require_admin(session, workspace_id, actor.user_id)
        target = users.get(target_id)
        current = repo.membership(session, workspace_id, target_id)
        if target is None or (current is None and (role is None or target.disabled_at is not None)):
            raise AuthError("RESOURCE_NOT_FOUND")
        if current is not None and current.role == role:
            return repo.member_view(current, target.login_name)
        if current is not None and current.role == "admin" and target.disabled_at is None:
            _require_other_admin(session, workspace_id, target_id)

        metadata = {"old_role": current.role if current is not None else None, "role": role}
        if role is None:
            assert current is not None
            session.delete(current)
            action = "workspace_member.removed"
        elif current is None:
            current = WorkspaceMember(workspace_id=workspace_id, user_id=target_id, role=role)
            session.add(current)
            action = "workspace_member.added"
        else:
            current.role = role
            action = "workspace_member.role_changed"
        append_audit_event(
            session,
            workspace_id=workspace_id,
            actor_id=actor.user_id,
            actor_kind="user",
            action=action,
            resource_type="workspace_member",
            resource_id=target_id,
            request_id=request_id,
            metadata=metadata,
        )
        session.flush()
        return repo.member_view(current, target.login_name) if role is not None else None


def _check_host_credentials(session: Session, login_name: str, password: str) -> tuple[UUID, str]:
    with session.begin():
        proof = auth_repo.find_active_login(session, normalize_login_name(login_name))
    if not verify_password(password, proof[1] if proof is not None else None) or proof is None:
        raise AuthError("INVALID_CREDENTIALS")
    return proof


def _add_user(session: Session, login_name: str, password_hash: str) -> User:
    user = User(login_name=login_name, password_hash=password_hash)
    session.add(user)
    try:
        session.flush()
    except IntegrityError as error:
        if (
            getattr(getattr(error.orig, "diag", None), "constraint_name", None)
            == "uq_users_login_name"
        ):
            raise AuthError("LOGIN_NAME_CONFLICT") from None
        raise
    return user


def provision_user(
    session: Session,
    workspace_id: UUID,
    login_name: str,
    password: str,
    *,
    host_admin: tuple[str, str] | None,
    request_id: str,
) -> UUID:
    login_name = normalize_login_name(login_name)
    password_hash = hash_password(password)
    proof = _check_host_credentials(session, *host_admin) if host_admin is not None else None
    with session.begin():
        if proof is not None:
            actor_id, expected_hash = proof
            actor = auth_repo.lock_users(session, actor_id).get(actor_id)
            if (
                actor is None
                or actor.disabled_at is not None
                or actor.password_hash != expected_hash
            ):
                raise AuthError("INVALID_CREDENTIALS")
        if not repo.lock_workspaces(session, [workspace_id]):
            raise AuthError("RESOURCE_NOT_FOUND")
        if proof is None:
            existing = session.scalar(
                select(WorkspaceMember.user_id)
                .where(WorkspaceMember.workspace_id == workspace_id)
                .limit(1)
            )
            bootstrapped = session.scalar(
                select(AuditEvent.id)
                .where(
                    AuditEvent.workspace_id == workspace_id,
                    AuditEvent.resource_type == "workspace",
                    AuditEvent.resource_id == workspace_id,
                    AuditEvent.action == "workspace.admin_bootstrapped",
                )
                .limit(1)
            )
            if existing is not None or bootstrapped is not None:
                raise AuthError("ALREADY_INITIALIZED")
        else:
            _require_admin(session, workspace_id, actor_id)

        user = _add_user(session, login_name, password_hash)
        if proof is None:
            actor_id = user.id
            session.add(WorkspaceMember(workspace_id=workspace_id, user_id=user.id, role="admin"))
            append_audit_event(
                session,
                workspace_id=workspace_id,
                actor_id=actor_id,
                actor_kind="user",
                action="workspace.admin_bootstrapped",
                resource_type="workspace",
                resource_id=workspace_id,
                request_id=request_id,
                metadata={"source": "host_bootstrap", "role": "admin"},
            )
        append_audit_event(
            session,
            workspace_id=workspace_id,
            actor_id=actor_id,
            actor_kind="user",
            action="user.created",
            resource_type="user",
            resource_id=user.id,
            request_id=request_id,
            metadata={"source": "host_bootstrap" if proof is None else "host_cli"},
        )
        return user.id


def administer_account(
    session: Session,
    workspace_id: UUID,
    target_id: UUID,
    action: AccountAction,
    *,
    request_id: str,
    session_actor: SessionIdentity | None = None,
    host_admin: tuple[str, str] | None = None,
) -> None:
    if (session_actor is None) == (host_admin is None):
        raise ValueError("Exactly one administrator credential is required")
    if session_actor is not None:
        actor_id, expected_hash = session_actor.user_id, None
    else:
        assert host_admin is not None
        actor_id, expected_hash = _check_host_credentials(session, *host_admin)

    with session.begin():
        users = auth_repo.lock_users(session, actor_id, target_id)
        actor, target = users.get(actor_id), users.get(target_id)
        if actor is None or actor.disabled_at is not None:
            raise AuthError("INVALID_TOKEN")
        if session_actor is not None and not auth_repo.session_is_active(
            session, session_actor.session_id, actor_id
        ):
            raise AuthError("INVALID_TOKEN")
        if host_admin is not None and actor.password_hash != expected_hash:
            raise AuthError("INVALID_CREDENTIALS")
        target_memberships = repo.memberships_for_user(session, target_id)
        scopes = {member.workspace_id for member in target_memberships}
        if target is None or (session_actor is not None and workspace_id not in scopes):
            raise AuthError("RESOURCE_NOT_FOUND")
        scopes.add(workspace_id)
        repo.lock_workspaces(session, sorted(scopes))
        _require_admin(session, workspace_id, actor_id)
        for scope in sorted(scopes - {workspace_id}):
            if repo.active_role(session, scope, actor_id) != "admin":
                raise AuthError("FORBIDDEN")

        if action == "disable":
            if target.disabled_at is not None:
                return
            for member in target_memberships:
                if member.role == "admin":
                    _require_other_admin(session, member.workspace_id, target_id)
            target.disabled_at = auth_repo.database_time(session)
        elif action == "enable":
            if target.disabled_at is None:
                return
            target.disabled_at = None

        audit_action = {
            "disable": "user.disabled",
            "enable": "user.enabled",
            "revoke_sessions": "user.sessions_revoked",
        }[action]
        if action != "enable":
            auth_repo.revoke_sessions(session, target_id)

        for scope in sorted(scopes):
            append_audit_event(
                session,
                workspace_id=scope,
                actor_id=actor_id,
                actor_kind="user",
                action=audit_action,
                resource_type="user",
                resource_id=target_id,
                request_id=request_id,
                metadata={"source": "host_cli" if host_admin is not None else "web"},
            )
