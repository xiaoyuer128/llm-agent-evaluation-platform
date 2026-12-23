"""Verify account DDL, history preservation and destructive-downgrade prevention."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from sqlalchemy import MetaData, Table, inspect, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from backend.app.core.auth import hash_password
from backend.app.db.auth import prune_login_buckets
from backend.app.db.base import Base
from backend.app.db.models import (
    AuditEvent,
    AuthLoginBucket,
    LegacyActorMapping,
    User,
    UserSession,
    WorkspaceMember,
)
from backend.app.db.workspaces import LEGACY_WORKSPACE_ID

pytestmark = pytest.mark.integration
_HEAD = "0003_p1_authentication"
_PREVIOUS = "0002_p1_workspaces"
_HASH_FIXTURE = "Migration-only fixture passphrase"


def test_upgrade_from_p1_01_maps_history_without_rewriting_audit_rows(
    isolated_database, migrate
) -> None:
    _, engine = isolated_database
    historical_actor, dataset_actor, event_id = uuid4(), uuid4(), uuid4()
    created_at = datetime(2022, 4, 9, 11, 20, 1, tzinfo=UTC)
    migrate(_PREVIOUS)
    with engine.begin() as connection:
        events = Table("audit_events", MetaData(), autoload_with=connection)
        datasets = Table("datasets", MetaData(), autoload_with=connection)
        dataset_id = connection.scalar(
            datasets.insert()
            .values(
                workspace_id=LEGACY_WORKSPACE_ID,
                name="Historical",
                kind="llm",
                description="",
                created_by=dataset_actor,
                created_at=created_at,
            )
            .returning(datasets.c.id)
        )
        values = {
            "id": event_id,
            "actor_id": historical_actor,
            "action": "dataset.saved",
            "workspace_id": LEGACY_WORKSPACE_ID,
            "resource_type": "dataset",
            "resource_id": dataset_id,
            "request_id": "pre-auth-history",
            "created_at": created_at,
            "metadata": {"fixture": "history"},
        }
        connection.execute(events.insert().values(**values))
        before = connection.execute(text("SELECT ctid, xmin FROM audit_events")).one()
    migrate("head")
    with engine.begin() as connection:
        events = AuditEvent.__table__
        row = dict(connection.execute(select(events)).mappings().one())
        assert row == values | {"actor_kind": "legacy"}
        assert connection.execute(text("SELECT ctid, xmin FROM audit_events")).one() == before
        mappings = connection.execute(select(LegacyActorMapping.__table__)).mappings().all()
        assert {item["original_actor_id"] for item in mappings} == {historical_actor, dataset_actor}
        assert all(item["workspace_id"] == LEGACY_WORKSPACE_ID for item in mappings)
        assert all(
            item["source"] == "pre_authentication" and item["migration_revision"] == _HEAD
            for item in mappings
        )
        assert connection.execute(select(User.id)).all() == []
        assert connection.execute(select(WorkspaceMember.user_id)).all() == []

        with pytest.raises(IntegrityError), connection.begin_nested():
            connection.execute(events.update().values(actor_kind="user"))
        with pytest.raises(IntegrityError), connection.begin_nested():
            connection.execute(events.insert().values(**(values | {"id": uuid4()})))

    migrate(_PREVIOUS, downgrade=True)
    migrate("head")
    with engine.connect() as connection:
        assert MigrationContext.configure(connection).get_current_heads() == (_HEAD,)
        assert connection.scalar(select(AuditEvent.actor_id)) == historical_actor


def test_empty_upgrade_matches_auth_metadata_and_postgresql_constraints(
    isolated_database, migrate
) -> None:
    _, engine = isolated_database
    migrate("head")
    with engine.begin() as connection:
        assert MigrationContext.configure(connection).get_current_heads() == (_HEAD,)
        inspector = inspect(connection)
        assert "workspace_id" not in {c["name"] for c in inspector.get_columns("users")}
        assert "workspace_id" not in {c["name"] for c in inspector.get_columns("user_sessions")}
        context = MigrationContext.configure(connection, opts={"compare_type": True})
        assert compare_metadata(context, Base.metadata) == []
        users = User.__table__
        password_hash = hash_password(_HASH_FIXTURE)
        user = connection.scalar(
            users.insert()
            .values(login_name="alice", password_hash=password_hash)
            .returning(users.c.id)
        )
        now = datetime.now(UTC)
        sessions = UserSession.__table__
        membership = WorkspaceMember.__table__
        valid_session = dict(
            user_id=user,
            token_digest=b"a" * 32,
            csrf_digest=b"b" * 32,
            expires_at=now + timedelta(hours=12),
        )
        connection.execute(sessions.insert().values(**valid_session))
        connection.execute(
            membership.insert().values(workspace_id=LEGACY_WORKSPACE_ID, user_id=user, role="admin")
        )
        failures = (
            users.insert().values(login_name="alice", password_hash=password_hash),
            users.insert().values(login_name="UPPER", password_hash=password_hash),
            users.insert().values(login_name="blankhash", password_hash="plaintext"),
            sessions.insert().values(**valid_session),
            sessions.insert().values(**(valid_session | {"token_digest": b"too short"})),
            sessions.insert().values(
                **(valid_session | {"token_digest": b"x" * 32, "user_id": uuid4()})
            ),
            membership.insert().values(
                workspace_id=LEGACY_WORKSPACE_ID, user_id=user, role="viewer"
            ),
            membership.insert().values(workspace_id=uuid4(), user_id=user, role="viewer"),
            membership.update().values(role="root"),
        )
        for statement in failures:
            with pytest.raises(IntegrityError), connection.begin_nested():
                connection.execute(statement)

    with pytest.raises(DBAPIError, match="authentication data or audit provenance would be lost"):
        migrate(_PREVIOUS, downgrade=True)
    with engine.connect() as connection:
        assert MigrationContext.configure(connection).get_current_heads() == (_HEAD,)
        assert connection.scalar(select(User.id)) == user


def test_bucket_pruning_preserves_the_active_window(isolated_database, migrate) -> None:
    _, engine = isolated_database
    migrate("head")
    with Session(engine) as session, session.begin():
        now = session.scalar(select(text("clock_timestamp()")))
        window = timedelta(minutes=15)
        session.add_all(
            [
                AuthLoginBucket(
                    scope="login",
                    key_digest=b"a" * 32,
                    window_started_at=now - window,
                    expires_at=now,
                    attempt_count=5,
                ),
                AuthLoginBucket(
                    scope="login",
                    key_digest=b"b" * 32,
                    window_started_at=now,
                    expires_at=now + window,
                    attempt_count=4,
                ),
            ]
        )
        session.flush()
        assert prune_login_buckets(session) == 1
        assert session.scalars(select(AuthLoginBucket.key_digest)).all() == [b"b" * 32]
