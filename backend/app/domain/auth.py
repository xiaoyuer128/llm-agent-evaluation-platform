"""Account login, absolute session lifetime and credential verification."""

from dataclasses import dataclass
from datetime import UTC, datetime
from ipaddress import ip_address
from math import ceil
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.auth import (
    LOGIN_WINDOW,
    SESSION_LIFETIME,
    new_token,
    token_digest,
    verify_password,
)
from backend.app.db import auth as repo
from backend.app.db.audit import append_audit_event
from backend.app.db.models import AuditEvent, UserSession, WorkspaceMember
from backend.app.schemas.auth import SessionView


class AuthError(Exception):
    def __init__(self, code: str, *, retry_after: int | None = None) -> None:
        self.code = code
        self.retry_after = retry_after
        super().__init__(code)


@dataclass(frozen=True)
class SessionIdentity:
    session_id: UUID
    user_id: UUID
    login_name: str
    expires_at: datetime
    csrf_digest: bytes

    def public_view(self) -> SessionView:
        return SessionView(
            user_id=self.user_id, login_name=self.login_name, expires_at=self.expires_at
        )


def _origin_key(peer: str | None) -> str:
    try:
        return str(ip_address(peer))
    except ValueError:
        return "unknown"


def _check_login_limits(session: Session, peer: str | None, login_name: str, key: str) -> None:
    with session.begin():
        now = repo.database_time(session).astimezone(UTC)
        window_start = now.replace(minute=now.minute // 15 * 15, second=0, microsecond=0)
        allowed = repo.take_login_slot(session, "origin", _origin_key(peer), key, window_start)
        if allowed:
            allowed = repo.take_login_slot(session, "login", login_name, key, window_start)
        if not allowed:
            retry_at = window_start + LOGIN_WINDOW
            delay = max(1, ceil((retry_at - repo.database_time(session)).total_seconds()))
    # A failed credential check or a blocked login bucket must still consume the source slot.
    if not allowed:
        raise AuthError("RATE_LIMITED", retry_after=delay)


def login(
    session: Session,
    login_name: str,
    password: str,
    *,
    peer: str | None,
    rate_key: str,
    request_id: str,
) -> tuple[SessionView, str, str]:
    _check_login_limits(session, peer, login_name, rate_key)
    with session.begin():
        proof = repo.find_active_login(session, login_name)

    if not verify_password(password, proof[1] if proof is not None else None) or proof is None:
        raise AuthError("INVALID_CREDENTIALS")
    user_id, password_hash = proof

    session_token, csrf_token = new_token(), new_token()
    with session.begin():
        current = repo.lock_users(session, user_id).get(user_id)
        if (
            current is None
            or current.disabled_at is not None
            or current.password_hash != password_hash
        ):
            raise AuthError("INVALID_CREDENTIALS")

        now = repo.database_time(session)
        row = UserSession(
            user_id=current.id,
            token_digest=token_digest(session_token),
            csrf_digest=token_digest(csrf_token),
            created_at=now,
            expires_at=now + SESSION_LIFETIME,
        )
        session.add(row)
        session.flush()
        for workspace_id in _session_audit_workspaces(session, current.id):
            append_audit_event(
                session,
                workspace_id=workspace_id,
                actor_id=current.id,
                actor_kind="user",
                action="session.created",
                resource_type="user_session",
                resource_id=row.id,
                request_id=request_id,
                metadata={"source": "login"},
            )
        view = SessionView(
            user_id=current.id, login_name=current.login_name, expires_at=row.expires_at
        )
    return view, session_token, csrf_token


def identify_session(session: Session, raw_token: str | None) -> SessionIdentity:
    digest = token_digest(raw_token)
    if digest is None:
        raise AuthError("INVALID_TOKEN")
    with session.begin():
        result = repo.session_by_digest(session, digest)
        if result is None:
            raise AuthError("INVALID_TOKEN")
        record, user = result
        return SessionIdentity(
            record.id, user.id, user.login_name, record.expires_at, record.csrf_digest
        )


def logout(session: Session, identity: SessionIdentity, *, request_id: str) -> None:
    with session.begin():
        repo.lock_users(session, identity.user_id)
        if not repo.session_is_active(session, identity.session_id, identity.user_id):
            raise AuthError("INVALID_TOKEN")
        repo.revoke_sessions(session, identity.user_id, session_id=identity.session_id)
        for workspace_id in _session_audit_workspaces(session, identity.user_id):
            append_audit_event(
                session,
                workspace_id=workspace_id,
                actor_id=identity.user_id,
                actor_kind="user",
                action="session.revoked",
                resource_type="user_session",
                resource_id=identity.session_id,
                request_id=request_id,
                metadata={"source": "logout"},
            )


def _session_audit_workspaces(session: Session, user_id: UUID) -> list[UUID]:
    workspaces = list(
        session.scalars(
            select(WorkspaceMember.workspace_id)
            .where(WorkspaceMember.user_id == user_id)
            .order_by(WorkspaceMember.workspace_id)
        )
    )
    if workspaces:
        return workspaces

    # Preserve the audit destination of a host-provisioned account without membership.
    origin = session.scalar(
        select(AuditEvent.workspace_id)
        .where(
            AuditEvent.action == "user.created",
            AuditEvent.resource_type == "user",
            AuditEvent.resource_id == user_id,
        )
        .order_by(AuditEvent.created_at, AuditEvent.id)
        .limit(1)
    )
    return [origin] if origin is not None else []
