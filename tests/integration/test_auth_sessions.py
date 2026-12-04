"""P1-02 authentication and authorization through HTTP against PostgreSQL 17."""

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select, update
from sqlalchemy.orm import Session

from backend.app.core.auth import new_token, token_digest
from backend.app.core.settings import Settings
from backend.app.db.models import (
    AuditEvent,
    AuthLoginBucket,
    User,
    UserSession,
    Workspace,
    WorkspaceMember,
)
from backend.app.db.workspaces import LEGACY_WORKSPACE_ID
from backend.app.domain import auth
from backend.app.domain.accounts import administer_account, provision_user
from backend.app.domain.auth import AuthError
from backend.app.main import create_app
from scripts import accounts as cli

pytestmark = pytest.mark.integration
_A = LEGACY_WORKSPACE_ID
_B = UUID(int=29)
_ORIGIN = "https://eval.test"
_PASSWORD = "P1-02 integration fixture passphrase"
_TOKEN = "dev-bearer-integration-fixture"
_KEY = "p102-test-only-dedicated-rate-limit-key"
_ROOT = "/api/v1"
_CONFIG = {
    "config_key": "example",
    "kind": "llm",
    "adapter_key": "fake",
    "provider": "fake",
    "model_name": "echo",
    "provider_endpoint_ref": "fake",
}


@pytest.fixture
def accounts_db(isolated_database, migrate) -> tuple[Engine, UUID, UUID, UUID]:
    _, engine = isolated_database
    migrate("head")
    with Session(engine) as session:
        with session.begin():
            session.add(Workspace(id=_B, slug="secondary", name="Secondary"))
        first = provision_user(
            session,
            _A,
            " Alice ",
            _PASSWORD,
            host_admin=None,
            request_id="bootstrap-a",
        )
        second = provision_user(
            session,
            _B,
            "Bob",
            _PASSWORD,
            host_admin=None,
            request_id="bootstrap-b",
        )
        orphan = provision_user(
            session,
            _A,
            "Unassigned",
            _PASSWORD,
            host_admin=("ALICE", _PASSWORD),
            request_id="create-target",
        )
    return engine, first, second, orphan


@contextmanager
def _client(engine: Engine, env: str = "test") -> Iterator[TestClient]:
    dev = (
        {
            "dev_auth_token": _TOKEN,
            "dev_auth_role": "admin",
            "dev_auth_subject_id": UUID(int=501),
            "dev_auth_workspace_id": _A,
        }
        if env == "test"
        else {}
    )
    settings = Settings(
        app_env=env,
        database_url=engine.url.render_as_string(hide_password=False),
        cursor_signing_key="p102-test-only-cursor-key",
        auth_allowed_origins=(_ORIGIN,),
        auth_rate_limit_key=_KEY,
        **dev,
    )
    with TestClient(
        create_app(settings=settings, enable_database_readiness=True),
        base_url=_ORIGIN,
        raise_server_exceptions=False,
    ) as client:
        yield client


def _login(client: TestClient, name: str, password: str = _PASSWORD):
    return client.post(
        f"{_ROOT}/auth/login",
        headers={"Origin": _ORIGIN},
        json={"login_name": name, "password": password},
    )


def _write(
    client: TestClient, workspace: UUID = _A, request_id: str = "auth-test"
) -> dict[str, str]:
    return {
        "Origin": _ORIGIN,
        "X-CSRF-Token": client.cookies["eval_csrf"],
        "X-Workspace-ID": str(workspace),
        "X-Request-ID": request_id,
    }


def _scope(workspace: UUID) -> dict[str, str]:
    return {"X-Workspace-ID": str(workspace)}


def _error(response, status: int, code: str) -> None:
    assert response.status_code == status, response.text
    error = response.json()["error"]
    assert error["code"] == code, response.text
    assert error["request_id"] == response.headers["X-Request-ID"]
    assert _PASSWORD not in response.text


def _assign(client: TestClient, target: UUID, scope: UUID, role: str):
    return client.put(
        f"{_ROOT}/workspace-members/{target}",
        headers=_write(client, scope),
        json={"role": role},
    )


def test_cookie_attributes_digests_logout_and_replay(accounts_db) -> None:
    engine, first, _, _ = accounts_db
    with _client(engine) as client:
        response = _login(client, " ALICE ")
        assert response.status_code == 200, response.text
        assert response.json()["user_id"] == str(first)
        assert response.json()["login_name"] == "alice"
        assert set(response.json()) == {"user_id", "login_name", "expires_at"}
        assert response.headers["Cache-Control"] == "no-store"
        cookies = response.headers.get_list("Set-Cookie")
        assert len(cookies) == 2
        for cookie in cookies:
            assert "Max-Age=43200" in cookie and "Path=/" in cookie
            assert "SameSite=lax" in cookie and "Secure" in cookie
            assert "Domain=" not in cookie
            assert ("HttpOnly" in cookie) == cookie.startswith("eval_session=")
        token, csrf = client.cookies["eval_session"], client.cookies["eval_csrf"]
        assert token != csrf and token not in response.text and csrf not in response.text
        with Session(engine) as session:
            stored = session.scalar(select(UserSession).where(UserSession.user_id == first))
            assert stored.token_digest == token_digest(token)
            assert stored.csrf_digest == token_digest(csrf)
            assert stored.expires_at - stored.created_at == timedelta(hours=12)
        assert client.get(f"{_ROOT}/auth/session").json() == response.json()
        duplicate = client.get(
            f"{_ROOT}/auth/session",
            headers={"Cookie": f"eval_session={token}; eval_session={token}"},
        )
        _error(duplicate, 401, "INVALID_TOKEN")
        for headers in (
            {"Origin": _ORIGIN},
            {"Origin": _ORIGIN, "X-CSRF-Token": new_token()},
            _write(client) | {"Origin": "https://evil.eval.test"},
        ):
            _error(client.post(f"{_ROOT}/auth/logout", headers=headers), 403, "CSRF_INVALID")
        assert client.get(f"{_ROOT}/auth/session").status_code == 200
        logged_out = client.post(
            f"{_ROOT}/auth/logout", headers=_write(client, request_id="logout-a")
        )
        assert logged_out.status_code == 204
        assert all("Max-Age=0" in cookie for cookie in logged_out.headers.get_list("Set-Cookie"))
        _error(
            client.get(f"{_ROOT}/auth/session", headers={"Cookie": f"eval_session={token}"}),
            401,
            "INVALID_TOKEN",
        )
        _error(
            client.post(
                f"{_ROOT}/datasets",
                json={"name": "Revoked session", "kind": "llm"},
                headers=_scope(_A)
                | {
                    "Origin": _ORIGIN,
                    "X-CSRF-Token": csrf,
                    "Cookie": f"eval_session={token}; eval_csrf={csrf}",
                },
            ),
            401,
            "INVALID_TOKEN",
        )
        with Session(engine) as session:
            audit = session.scalar(select(AuditEvent).where(AuditEvent.request_id == "logout-a"))
            assert audit.action == "session.revoked" and audit.actor_kind == "user"
            assert audit.actor_id == first and audit.workspace_id == _A
            assert token not in repr(audit.event_metadata) and csrf not in repr(
                audit.event_metadata
            )


def test_login_errors_are_uniform_and_expiration_is_checked_in_postgresql(accounts_db) -> None:
    engine, first, _, orphan = accounts_db
    with Session(engine) as session:
        administer_account(
            session,
            _A,
            orphan,
            "disable",
            host_admin=("alice", _PASSWORD),
            request_id="disable-orphan",
        )
    with _client(engine) as client:
        errors = [
            _login(client, name, password)
            for name, password in (
                ("alice", "wrong password"),
                ("unknown", _PASSWORD),
                ("unassigned", _PASSWORD),
            )
        ]
        for result in errors:
            _error(result, 401, "INVALID_CREDENTIALS")
            assert not result.headers.get_list("Set-Cookie")
        assert len({item.json()["error"]["message"] for item in errors}) == 1
        assert _login(client, "alice").status_code == 200
        with engine.begin() as connection:
            connection.execute(
                update(UserSession)
                .where(UserSession.user_id == first)
                .values(
                    created_at=func.now() - timedelta(hours=13),
                    expires_at=func.now() - timedelta(hours=1),
                )
            )
        _error(client.get(f"{_ROOT}/auth/session"), 401, "INVALID_TOKEN")


def test_sessions_isolate_existing_resources_and_cursors(accounts_db) -> None:
    engine, first, _, _ = accounts_db
    with _client(engine) as a, _client(engine) as b:
        assert _login(a, "alice").status_code == _login(b, "bob").status_code == 200
        assert [item["id"] for item in a.get(f"{_ROOT}/workspaces").json()["items"]] == [str(_A)]
        assert [item["id"] for item in b.get(f"{_ROOT}/workspaces").json()["items"]] == [str(_B)]
        for client, ws in ((a, _A), (b, _B)):
            for n in ("First", "Second"):
                assert (
                    client.post(
                        f"{_ROOT}/datasets",
                        json={"name": n, "kind": "llm"},
                        headers=_write(client, ws),
                    ).status_code
                    == 201
                )
        dataset_a = a.get(f"{_ROOT}/datasets", headers=_scope(_A)).json()["items"][0]["id"]
        dataset_b = b.get(f"{_ROOT}/datasets", headers=_scope(_B)).json()["items"][0]["id"]
        for client, ws, other, other_dataset in ((a, _A, _B, dataset_b), (b, _B, _A, dataset_a)):
            _error(
                client.get(f"{_ROOT}/datasets", headers=_scope(other)), 404, "RESOURCE_NOT_FOUND"
            )
            _error(
                client.get(f"{_ROOT}/datasets/{other_dataset}/versions", headers=_scope(ws)),
                404,
                "RESOURCE_NOT_FOUND",
            )
        assert _assign(b, first, _B, "viewer").status_code == 200
        page = a.get(f"{_ROOT}/datasets", params={"limit": 1}, headers=_scope(_A)).json()
        assert page["next_cursor"]
        _error(
            a.get(f"{_ROOT}/datasets", params={"cursor": page["next_cursor"]}, headers=_scope(_B)),
            400,
            "INVALID_CURSOR",
        )
        _error(
            a.post(f"{_ROOT}/datasets", json={"name": "No", "kind": "llm"}, headers=_write(a, _B)),
            403,
            "FORBIDDEN",
        )
        assert _assign(b, first, _B, "operator").status_code == 200
        assert (
            a.post(
                f"{_ROOT}/datasets",
                json={"name": "Operator", "kind": "llm"},
                headers=_write(a, _B),
            ).status_code
            == 201
        )
        _error(
            a.post(f"{_ROOT}/model-configs", json=_CONFIG, headers=_write(a, _B)), 403, "FORBIDDEN"
        )
        config = a.post(f"{_ROOT}/model-configs", json=_CONFIG, headers=_write(a))
        assert config.status_code == 201, config.text
        _error(
            b.post(
                f"{_ROOT}/model-configs/{config.json()['id']}:disable",
                headers=_write(b, _B),
            ),
            404,
            "RESOURCE_NOT_FOUND",
        )
        assert (
            b.delete(f"{_ROOT}/workspace-members/{first}", headers=_write(b, _B)).status_code == 204
        )
        _error(a.get(f"{_ROOT}/datasets", headers=_scope(_B)), 404, "RESOURCE_NOT_FOUND")


def test_development_bearer_cannot_override_session_or_membership(accounts_db) -> None:
    engine, _, _, orphan = accounts_db
    auth = {"Authorization": f"Bearer {_TOKEN}"}
    with _client(engine) as client:
        assert client.get(f"{_ROOT}/datasets", headers=auth | _scope(_A)).status_code == 200
        _error(
            client.get(f"{_ROOT}/datasets", headers=auth | _scope(_B)), 404, "RESOURCE_NOT_FOUND"
        )
        _error(client.get(f"{_ROOT}/workspaces", headers=auth), 401, "INVALID_TOKEN")
        _error(
            client.put(
                f"{_ROOT}/workspace-members/{orphan}",
                json={"role": "admin"},
                headers=auth | _scope(_A),
            ),
            401,
            "INVALID_TOKEN",
        )
        _error(
            client.post(
                f"{_ROOT}/accounts/{orphan}:disable",
                headers=auth | _scope(_A),
            ),
            401,
            "INVALID_TOKEN",
        )
        assert _login(client, "bob").status_code == 200
        _error(client.get(f"{_ROOT}/datasets", headers=auth | _scope(_A)), 401, "INVALID_TOKEN")
        _error(client.get(f"{_ROOT}/datasets", headers=_scope(_A)), 404, "RESOURCE_NOT_FOUND")

    with _client(engine, "production") as client:
        assert client.get("/health/ready").status_code == 200
        _error(client.get(f"{_ROOT}/datasets", headers=auth | _scope(_A)), 401, "INVALID_TOKEN")
        assert _login(client, "bob").status_code == 200
        assert client.get(f"{_ROOT}/datasets", headers=_scope(_B)).status_code == 200
        _error(client.get(f"{_ROOT}/datasets", headers=_scope(_A)), 404, "RESOURCE_NOT_FOUND")


@pytest.mark.parametrize("role", ["viewer", "operator"])
def test_membership_management_requires_admin_and_origin_has_no_side_effect(
    accounts_db, role
) -> None:
    engine, first, _, orphan = accounts_db
    with _client(engine) as a, _client(engine) as b:
        assert _login(a, "alice").status_code == _login(b, "bob").status_code == 200
        assert _assign(b, first, _B, role).status_code == 200
        _error(a.get(f"{_ROOT}/workspace-members", headers=_scope(_B)), 403, "FORBIDDEN")
        _error(_assign(a, orphan, _B, "admin"), 403, "FORBIDDEN")
        _error(
            b.put(
                f"{_ROOT}/workspace-members/{orphan}",
                json={"role": "viewer"},
                headers=_write(b, _B) | {"Origin": "https://untrusted.test"},
            ),
            403,
            "CSRF_INVALID",
        )
        with Session(engine) as session:
            assert session.get(WorkspaceMember, (_B, orphan)) is None
        _error(_assign(b, uuid4(), _B, "viewer"), 404, "RESOURCE_NOT_FOUND")
        assert _assign(b, orphan, _B, "viewer").status_code == 200
        assert _assign(b, orphan, _B, "admin").status_code == 200
        response = b.get(
            f"{_ROOT}/workspace-members", params={"role": "admin", "limit": 1}, headers=_scope(_B)
        )
        assert response.status_code == 200
        cursor = response.json()["next_cursor"]
        assert cursor
        retry = b.get(
            f"{_ROOT}/workspace-members",
            params={"role": "admin", "cursor": cursor},
            headers=_scope(_B),
        )
        assert len(retry.json()["items"]) == 1
        _error(
            b.get(
                f"{_ROOT}/workspace-members",
                params={"role": "viewer", "cursor": cursor},
                headers=_scope(_B),
            ),
            400,
            "INVALID_CURSOR",
        )
        assert (
            b.delete(f"{_ROOT}/workspace-members/{orphan}", headers=_write(b, _B)).status_code
            == 204
        )
        with Session(engine) as session:
            audit = session.scalars(
                select(AuditEvent).where(
                    AuditEvent.workspace_id == _B,
                    AuditEvent.resource_id == orphan,
                )
            ).all()
            assert {row.action for row in audit} == {
                "workspace_member.added",
                "workspace_member.role_changed",
                "workspace_member.removed",
            }
            assert all(row.actor_kind == "user" and row.actor_id != first for row in audit)


def test_cross_workspace_account_change_is_atomic_and_orphan_is_host_only(accounts_db) -> None:
    engine, first, _, target = accounts_db
    with _client(engine) as a, _client(engine) as b, _client(engine) as user:
        assert _login(a, "alice").status_code == _login(b, "bob").status_code == 200
        assert _login(user, "unassigned").status_code == 200
        old_cookie = user.cookies["eval_session"]
        disable = f"{_ROOT}/accounts/{target}:disable"
        enable = f"{_ROOT}/accounts/{target}:enable"
        revoke = f"{_ROOT}/accounts/{target}/sessions"
        for call in (
            lambda: a.post(disable, headers=_write(a)),
            lambda: a.delete(revoke, headers=_write(a)),
        ):
            _error(call(), 404, "RESOURCE_NOT_FOUND")
        assert user.get(f"{_ROOT}/auth/session").status_code == 200
        assert _assign(a, target, _A, "operator").status_code == 200
        assert _assign(b, target, _B, "viewer").status_code == 200
        assert _assign(b, first, _B, "viewer").status_code == 200

        headers = _write(a, request_id="refused-global")
        _error(a.post(disable, headers=headers), 403, "FORBIDDEN")
        _error(a.delete(revoke, headers=headers), 403, "FORBIDDEN")
        assert user.get(f"{_ROOT}/auth/session").status_code == 200
        with Session(engine) as session:
            assert session.get(User, target).disabled_at is None
            assert (
                session.scalar(
                    select(func.count())
                    .select_from(AuditEvent)
                    .where(
                        AuditEvent.request_id == "refused-global",
                    )
                )
                == 0
            )

        assert _assign(b, first, _B, "admin").status_code == 200
        assert a.post(disable, headers=_write(a, request_id="authorized-global")).status_code == 204
        _error(user.get(f"{_ROOT}/auth/session"), 401, "INVALID_TOKEN")
        _error(_login(user, "unassigned"), 401, "INVALID_CREDENTIALS")
        assert a.post(enable, headers=_write(a)).status_code == 204
        _error(user.get(f"{_ROOT}/auth/session"), 401, "INVALID_TOKEN")
        assert _login(user, "unassigned").status_code == 200
        assert user.cookies["eval_session"] != old_cookie
        assert a.delete(revoke, headers=_write(a)).status_code == 204
        _error(user.get(f"{_ROOT}/auth/session"), 401, "INVALID_TOKEN")

        with Session(engine) as session:
            rows = session.scalars(
                select(AuditEvent).where(
                    AuditEvent.request_id == "authorized-global",
                )
            ).all()
            assert {row.workspace_id for row in rows} == {_A, _B}
            assert {row.actor_id for row in rows} == {first}
            assert {row.action for row in rows} == {"user.disabled"}


def test_workspace_retains_last_active_admin_during_racing_removals(accounts_db) -> None:
    engine, first, second, inactive = accounts_db
    with _client(engine) as a, _client(engine) as b:
        assert _login(a, "alice").status_code == _login(b, "bob").status_code == 200
        _error(a.delete(f"{_ROOT}/workspace-members/{first}", headers=_write(a)), 409, "LAST_ADMIN")
        _error(_assign(a, first, _A, "viewer"), 409, "LAST_ADMIN")
        assert _assign(a, inactive, _A, "admin").status_code == 200
        assert a.post(f"{_ROOT}/accounts/{inactive}:disable", headers=_write(a)).status_code == 204
        _error(a.post(f"{_ROOT}/accounts/{first}:disable", headers=_write(a)), 409, "LAST_ADMIN")
        assert (
            a.delete(f"{_ROOT}/workspace-members/{inactive}", headers=_write(a)).status_code == 204
        )
        assert _assign(a, second, _A, "admin").status_code == 200
        barrier = Barrier(2)

        def leave(client: TestClient, user_id: UUID) -> int:
            headers = _write(client)
            barrier.wait(timeout=10)
            return client.delete(
                f"{_ROOT}/workspace-members/{user_id}", headers=headers
            ).status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            pending = [pool.submit(leave, client, uid) for client, uid in ((a, first), (b, second))]
            assert sorted(future.result(timeout=20) for future in pending) == [204, 409]
        with Session(engine) as session:
            assert (
                session.scalar(
                    select(func.count())
                    .select_from(WorkspaceMember)
                    .where(
                        WorkspaceMember.workspace_id == _A,
                        WorkspaceMember.role == "admin",
                    )
                )
                == 1
            )


def test_concurrent_login_limit_is_atomic_and_bounds_bucket_creation(accounts_db) -> None:
    engine, _, _, _ = accounts_db
    with _client(engine) as client:
        barrier = Barrier(8)

        def bad_login(index: int):
            barrier.wait(timeout=10)
            return client.post(
                f"{_ROOT}/auth/login",
                headers={"Origin": _ORIGIN, "X-Forwarded-For": f"192.0.2.{index + 1}"},
                json={"login_name": " unassigned ", "password": "wrong"},
            )

        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(bad_login, range(8)))
        assert [result.status_code for result in results].count(401) == 5
        assert [result.status_code for result in results].count(429) == 3
        for result in results:
            if result.status_code == 429:
                _error(result, 429, "RATE_LIMITED")
                assert 1 <= int(result.headers["Retry-After"]) <= 900
        for i in range(22):
            assert _login(client, f"unknown-{i}").status_code == 401
        _error(_login(client, "new-login-key"), 429, "RATE_LIMITED")
        with Session(engine) as session:
            buckets = session.scalars(select(AuthLoginBucket)).all()
            sources = [row for row in buckets if row.scope == "origin"]
            names = [row for row in buckets if row.scope == "login"]
            assert len(sources) == 1 and sources[0].attempt_count == 30
            assert len(names) == 23 and max(row.attempt_count for row in names) == 5
            assert all(len(row.key_digest) == 32 for row in buckets)


def test_bootstrap_is_once_per_workspace_and_noninitial_provisioning_requires_admin(
    accounts_db,
) -> None:
    engine, _, _, _ = accounts_db
    with Session(engine) as session:
        with pytest.raises(AuthError, match="ALREADY_INITIALIZED"):
            provision_user(session, _A, "newadmin", _PASSWORD, host_admin=None, request_id="repeat")
        with pytest.raises(AuthError, match="RESOURCE_NOT_FOUND"):
            provision_user(
                session, uuid4(), "newadmin", _PASSWORD, host_admin=None, request_id="missing"
            )
        with pytest.raises(AuthError, match="RESOURCE_NOT_FOUND"):
            provision_user(
                session,
                _A,
                "unwanted",
                _PASSWORD,
                host_admin=("bob", _PASSWORD),
                request_id="denied",
            )
        assert session.scalar(select(func.count()).select_from(User)) == 3
        assert (
            session.scalar(
                select(func.count())
                .select_from(AuditEvent)
                .where(
                    AuditEvent.action == "workspace.admin_bootstrapped",
                )
            )
            == 2
        )


def test_cli_lifecycle_uses_real_accounts_with_no_session_or_secret_output(
    isolated_database, migrate, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    settings, engine = isolated_database
    migrate("head")
    monkeypatch.setattr(cli, "get_settings", lambda: settings)
    monkeypatch.setattr(cli, "_password", lambda _: _PASSWORD)
    scope = ["--workspace-id", str(_A)]
    admin = ["--admin-login", "host-admin"]
    assert cli.main(["bootstrap-admin", *scope, "--login-name", "host-admin"]) == 0
    assert cli.main(["create-user", *scope, *admin, "--login-name", "host-target"]) == 0

    with Session(engine) as session:
        user = session.scalar(select(User).where(User.login_name == "host-target"))
        target = ["--user-id", str(user.id)]
        assert user.password_hash.startswith("$argon2id$")
    assert cli.main(["revoke-sessions", *scope, *admin, *target]) == 0
    assert cli.main(["disable-user", *scope, *admin, *target]) == 0
    assert cli.main(["enable-user", *scope, *admin, *target]) == 0
    assert cli.main(["prune-login-buckets"]) == 0
    output = capsys.readouterr()
    assert _PASSWORD not in output.out + output.err
    assert "$argon2id$" not in output.out + output.err
    assert "Request ID:" in output.out
    with Session(engine) as session:
        assert session.get(User, user.id).disabled_at is None
        audits = session.scalars(
            select(AuditEvent.action).where(AuditEvent.resource_id == user.id)
        ).all()
        assert set(audits) == {
            "user.created",
            "user.disabled",
            "user.enabled",
            "user.sessions_revoked",
        }


@pytest.mark.parametrize("login_name", ["alice", "unassigned"])
def test_successful_login_audit_uses_server_scope_and_session_id(
    accounts_db, login_name: str
) -> None:
    engine, alice, _, unassigned = accounts_db
    actor_id = alice if login_name == "alice" else unassigned
    with _client(engine) as client:
        response = client.post(
            f"{_ROOT}/auth/login",
            headers={"Origin": _ORIGIN, "X-Workspace-ID": str(_B)},
            json={"login_name": login_name, "password": _PASSWORD},
        )
        assert response.status_code == 200
        token = client.cookies["eval_session"]
        csrf = client.cookies["eval_csrf"]

    with Session(engine) as session:
        stored = session.scalars(select(UserSession).where(UserSession.user_id == actor_id)).one()
        audit = session.scalars(
            select(AuditEvent).where(AuditEvent.request_id == response.headers["X-Request-ID"])
        ).one()
        assert (audit.workspace_id, audit.actor_id, audit.actor_kind) == (_A, actor_id, "user")
        assert (audit.action, audit.resource_type, audit.resource_id) == (
            "session.created",
            "user_session",
            stored.id,
        )
        assert audit.event_metadata == {"source": "login"}
        assert all(secret not in repr(audit.event_metadata) for secret in (token, csrf, _PASSWORD))


def test_login_rolls_back_session_if_audit_fails(
    accounts_db, monkeypatch: pytest.MonkeyPatch
) -> None:
    engine, user_id, _, _ = accounts_db

    def reject_audit(*args: object, **kwargs: object) -> None:
        raise RuntimeError("Test audit failure")

    monkeypatch.setattr(auth, "append_audit_event", reject_audit)
    with _client(engine) as client:
        response = _login(client, "alice")
        assert response.status_code == 500
        assert not response.headers.get_list("Set-Cookie")
    with Session(engine) as session:
        assert session.scalar(select(UserSession.id).where(UserSession.user_id == user_id)) is None
        assert (
            session.scalar(select(AuditEvent.id).where(AuditEvent.action == "session.created"))
            is None
        )


def test_login_limit_resets_at_fifteen_minute_window(
    accounts_db,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine, _, _, _ = accounts_db
    now = datetime(2026, 1, 1, tzinfo=UTC)
    monkeypatch.setattr(auth.repo, "database_time", lambda _: now)
    with _client(engine) as client:
        for _ in range(5):
            _error(_login(client, "alice", "wrong password"), 401, "INVALID_CREDENTIALS")

        now += timedelta(minutes=14, seconds=59)
        limited = _login(client, "alice", "wrong password")
        _error(limited, 429, "RATE_LIMITED")
        assert limited.headers["Retry-After"] == "1"

        now += timedelta(seconds=1)
        _error(_login(client, "alice", "wrong password"), 401, "INVALID_CREDENTIALS")

    with Session(engine) as session:
        buckets = session.scalars(
            select(AuthLoginBucket)
            .where(AuthLoginBucket.scope == "login")
            .order_by(AuthLoginBucket.window_started_at)
        ).all()
        assert [bucket.attempt_count for bucket in buckets] == [5, 1]
        assert buckets[1].window_started_at == buckets[0].expires_at
