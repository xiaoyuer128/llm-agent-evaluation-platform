"""PostgreSQL operations for accounts, sessions and login throttling."""

import hmac
from datetime import datetime
from uuid import UUID

from sqlalchemy import Select, delete, select, tuple_, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from sqlalchemy.sql import func

from backend.app.core.auth import LOGIN_LIMITS, LOGIN_WINDOW
from backend.app.db.models import AuthLoginBucket, User, UserSession


def database_time(session: Session) -> datetime:
    return session.execute(select(func.clock_timestamp())).scalar_one()


def find_active_login(session: Session, login_name: str) -> tuple[UUID, str] | None:
    row = session.execute(
        select(User.id, User.password_hash).where(
            User.login_name == login_name, User.disabled_at.is_(None)
        )
    ).one_or_none()
    return (row.id, row.password_hash) if row is not None else None


def lock_users(session: Session, *user_ids: UUID) -> dict[UUID, User]:
    rows = session.scalars(
        select(User)
        .where(User.id.in_(user_ids))
        .order_by(User.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    return {row.id: row for row in rows}


def _active_sessions() -> Select[tuple[UserSession, User]]:
    return (
        select(UserSession, User)
        .join(User, User.id == UserSession.user_id)
        .where(
            User.disabled_at.is_(None),
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > func.statement_timestamp(),
        )
    )


def session_by_digest(session: Session, digest: bytes) -> tuple[UserSession, User] | None:
    row = session.execute(
        _active_sessions().where(UserSession.token_digest == digest)
    ).one_or_none()
    return (row.UserSession, row.User) if row is not None else None


def session_is_active(session: Session, session_id: UUID, user_id: UUID) -> bool:
    return (
        session.execute(
            _active_sessions().where(UserSession.id == session_id, UserSession.user_id == user_id)
        ).first()
        is not None
    )


def revoke_sessions(session: Session, user_id: UUID, *, session_id: UUID | None = None) -> None:
    statement = update(UserSession).where(
        UserSession.user_id == user_id,
        UserSession.revoked_at.is_(None),
    )
    if session_id is not None:
        statement = statement.where(UserSession.id == session_id)
    session.execute(statement.values(revoked_at=func.statement_timestamp()))


def take_login_slot(
    session: Session, scope: str, value: str, key: str, window_start: datetime
) -> bool:
    digest = hmac.digest(key.encode(), f"{scope}\x00{value}".encode(), "sha256")
    bucket = AuthLoginBucket.__table__
    statement = (
        insert(bucket)
        .values(
            scope=scope,
            key_digest=digest,
            window_started_at=window_start,
            attempt_count=1,
            expires_at=window_start + LOGIN_WINDOW,
        )
        .on_conflict_do_update(
            index_elements=[bucket.c.scope, bucket.c.key_digest, bucket.c.window_started_at],
            set_={"attempt_count": bucket.c.attempt_count + 1},
            where=bucket.c.attempt_count < LOGIN_LIMITS[scope],
        )
        .returning(bucket.c.attempt_count)
    )
    return session.scalar(statement) is not None


def prune_login_buckets(session: Session) -> int:
    table = AuthLoginBucket.__table__
    columns = (table.c.scope, table.c.key_digest, table.c.window_started_at)
    expired = (
        select(*columns)
        .where(table.c.expires_at <= func.statement_timestamp())
        .order_by(table.c.expires_at, *columns)
        .limit(1000)
        .with_for_update(skip_locked=True)
    )
    result = session.execute(delete(table).where(tuple_(*columns).in_(expired)))
    return result.rowcount
