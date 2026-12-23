"""T19 and model configuration persistence against PostgreSQL 17."""

import os
from collections.abc import Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import contextmanager, nullcontext
from datetime import UTC, datetime
from threading import Barrier, Event
from time import monotonic
from unittest.mock import patch
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select, text, update
from sqlalchemy.orm import Session

from backend.app.api.security import Role
from backend.app.core.settings import Settings
from backend.app.db.models import AuditEvent, ModelConfig
from backend.app.db.workspaces import LEGACY_WORKSPACE_ID
from backend.app.domain import model_configs as service
from backend.app.main import create_app
from tests.integration.conftest import isolated_database as isolated_database
from tests.integration.conftest import migrate as migrate
from tests.integration.conftest import test_database as test_database

_ROOT = "/api/v1/model-configs"
_TOKEN = "fake-token-for-model-config-tests"
_REQUEST_ID = "model-config-api-test"
_SUBJECT = UUID(int=5)
_HEADERS = {
    "Authorization": f"Bearer {_TOKEN}",
    "X-Request-ID": _REQUEST_ID,
    "X-Workspace-ID": str(LEGACY_WORKSPACE_ID),
}
_BODY = {
    "config_key": "demo-model",
    "kind": "llm",
    "adapter_key": "fake",
    "provider": "fake",
    "model_name": "echo",
    "provider_endpoint_ref": "fake",
}


@pytest.fixture
def postgres(request: pytest.FixtureRequest) -> Engine:
    if not os.environ.get("TEST_DATABASE_URL"):
        pytest.skip("TEST_DATABASE_URL is required for model configuration persistence tests.")
    _, engine = request.getfixturevalue("isolated_database")
    request.getfixturevalue("migrate")("head")
    return engine


@contextmanager
def _client(
    role: Role = "admin", *, postgres: Engine | None = None, subject: UUID = _SUBJECT
) -> Iterator[TestClient]:
    settings = Settings(
        app_env="test",
        database_url=(
            postgres.url.render_as_string(hide_password=False)
            if postgres is not None
            else "postgresql+psycopg://app@127.0.0.1:1/model_config_http_only"
        ),
        log_level="DEBUG",
        cursor_signing_key="unit-test-only-cursor-key",
        dev_auth_token=_TOKEN,
        dev_auth_role=role,
        dev_auth_subject_id=subject,
        dev_auth_workspace_id=LEGACY_WORKSPACE_ID,
    )
    # The existing HTTP-only contract tests use an unreachable DSN on purpose.
    lookup = (
        patch("backend.app.api.workspace.workspace_exists", return_value=True)
        if postgres is None
        else nullcontext()
    )
    with (
        lookup,
        TestClient(
            create_app(settings=settings, enable_database_readiness=True),
            raise_server_exceptions=False,
        ) as client,
    ):
        yield client


def _create(client: TestClient, **overrides: object) -> dict:
    response = client.post(_ROOT, json=_BODY | overrides, headers=_HEADERS)
    assert response.status_code == 201, response.text
    return response.json()


def _listed(client: TestClient, **params: str | int | bool) -> dict:
    response = client.get(_ROOT, headers=_HEADERS, params=params)
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.parametrize(
    ("role", "disable"), [("viewer", False), ("operator", False), ("operator", True)]
)
def test_only_admin_can_write(role: Role, disable: bool) -> None:
    with _client(role) as client:
        if disable:
            response = client.post(f"{_ROOT}/{uuid4()}:disable", headers=_HEADERS)
        else:
            response = client.post(_ROOT, json=_BODY, headers=_HEADERS)
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


@pytest.mark.parametrize("method", ["list", "create", "disable"])
def test_authentication_required(method: str) -> None:
    with _client() as client:
        if method == "list":
            response = client.get(_ROOT)
        elif method == "create":
            response = client.post(_ROOT, json=_BODY)
        else:
            response = client.post(f"{_ROOT}/{uuid4()}:disable")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "AUTH_REQUIRED"


@pytest.mark.parametrize(
    ("overrides", "code"),
    [
        ({"revision": 9}, "VALIDATION_ERROR"),
        ({"config_key": ""}, "VALIDATION_ERROR"),
        ({"config_key": "bad.key"}, "VALIDATION_ERROR"),
        ({"config_key": "x" * 65}, "VALIDATION_ERROR"),
        ({"config_key": "模型"}, "VALIDATION_ERROR"),
        ({"kind": "agent"}, "VALIDATION_ERROR"),
        ({"adapter_key": "other"}, "VALIDATION_ERROR"),
        ({"provider": "other"}, "VALIDATION_ERROR"),
        ({"provider_endpoint_ref": "https://example.invalid"}, "ENDPOINT_NOT_ALLOWED"),
        ({"provider_endpoint_ref": "unapproved"}, "ENDPOINT_NOT_ALLOWED"),
        ({"model_name": "unregistered-fixture"}, "VALIDATION_ERROR"),
        ({"model_name": "   "}, "VALIDATION_ERROR"),
        ({"model_name": "x" * 129}, "VALIDATION_ERROR"),
        ({"credential_ref": None}, "VALIDATION_ERROR"),
        ({"api_key": "TEST_ONLY"}, "VALIDATION_ERROR"),
        ({"url": "https://example.invalid"}, "VALIDATION_ERROR"),
        ({"parameters": []}, "VALIDATION_ERROR"),
        ({"parameters": None}, "VALIDATION_ERROR"),
        ({"parameters": {"unexpected": True}}, "VALIDATION_ERROR"),
    ],
)
def test_rejects_invalid_create_fields(overrides: dict[str, object], code: str) -> None:
    with _client() as client:
        response = client.post(_ROOT, json=_BODY | overrides, headers=_HEADERS)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == code
    assert response.json()["error"]["request_id"] == response.headers["x-request-id"] == _REQUEST_ID


@pytest.mark.parametrize(
    "params", [{"kind": "other"}, {"enabled": "other"}, {"limit": 0}, {"limit": 201}]
)
def test_rejects_invalid_query(params: dict[str, str | int]) -> None:
    with _client("viewer") as client:
        response = client.get(_ROOT, params=params, headers=_HEADERS)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("data", [b"null", b"\xef\xbb\xbfnull", b'{"unexpected": 1}'])
def test_disable_rejects_nonempty_or_null_body(data: bytes) -> None:
    with _client() as client:
        response = client.post(
            f"{_ROOT}/{uuid4()}:disable",
            content=data,
            headers=_HEADERS | {"Content-Type": "application/json"},
        )
    assert response.status_code == 422


def test_openapi_declares_model_routes_auth_and_public_schemas() -> None:
    with _client() as client:
        spec = client.get("/openapi.json").json()
    paths = spec["paths"]
    for path, method, status in (
        (_ROOT, "get", "200"),
        (_ROOT, "post", "201"),
        (f"{_ROOT}/{{config_id}}:disable", "post", "200"),
    ):
        operation = paths[path][method]
        assert operation["security"] == [{"BearerAuth": []}, {"SessionCookie": []}]
        assert status in operation["responses"]
    schemas = spec["components"]["schemas"]
    assert not schemas["FakeParameters"]["additionalProperties"]
    assert "credential_ref" not in schemas["ModelConfigSummary"]["properties"]


def test_create_revisions_keep_history_and_support_fake_invocation(postgres: Engine) -> None:
    with _client(postgres=postgres) as client:
        first = _create(
            client, model_name=" echo ", provider=" fake ", provider_endpoint_ref=" fake "
        )
        second = _create(client, parameters={})
        independent = _create(client, config_key="different_key")
    assert [first["revision"], second["revision"], independent["revision"]] == [1, 2, 1]
    assert set(first) == {
        "id",
        "config_key",
        "revision",
        "kind",
        "provider",
        "model_name",
        "disabled_at",
    }
    assert first["id"] != second["id"]
    assert first["model_name"] == "echo"
    with Session(postgres) as session:
        configs = session.scalars(select(ModelConfig).order_by(ModelConfig.revision)).all()
        assert {str(config.id) for config in configs} == {
            first["id"],
            second["id"],
            independent["id"],
        }
        assert all(config.credential_ref is None and config.parameters == {} for config in configs)
        config = session.get(ModelConfig, UUID(first["id"]))
        assert config is not None
        session.expunge(config)
        audit = session.scalars(select(AuditEvent).order_by(AuditEvent.created_at)).all()
        assert {str(event.resource_id) for event in audit} == {
            first["id"],
            second["id"],
            independent["id"],
        }
        assert all(
            (event.action, event.actor_id, event.request_id, event.resource_type)
            == ("model_config.created", _SUBJECT, _REQUEST_ID, "model_config")
            and set(event.event_metadata) == {"revision"}
            for event in audit
        )
    assert service.invoke_model(
        config, {"question": "hello"}, workspace_id=LEGACY_WORKSPACE_ID, request_id=_REQUEST_ID
    ).output == {"question": "hello"}


def test_viewer_filters_and_pages_by_stable_sort_order(postgres: Engine) -> None:
    with _client(postgres=postgres) as client:
        first = _create(client, config_key="alpha")
        second = _create(client, config_key="beta")
        result = client.post(f"{_ROOT}/{first['id']}:disable", headers=_HEADERS)
        assert result.status_code == 200
    with Session(postgres) as session, session.begin():
        # The schema supports Agent rows even though M1 public creation only accepts LLM.
        agent = ModelConfig(
            workspace_id=LEGACY_WORKSPACE_ID,
            config_key="stored_agent",
            revision=1,
            kind="agent",
            adapter_key="stored",
            provider="stored",
            model_name="stored",
            provider_endpoint_ref="stored",
            parameters={},
        )
        session.add(agent)
        session.flush()
        agent_id = str(agent.id)
        session.execute(update(ModelConfig).values(created_at=datetime(2026, 1, 1, tzinfo=UTC)))

    with _client("viewer", postgres=postgres) as reader:
        expected_ids = sorted((first["id"], second["id"], agent_id), reverse=True)
        page = _listed(reader, limit=1)
        assert [row["id"] for row in page["items"]] == expected_ids[:1]
        assert isinstance(page["next_cursor"], str)
        second_page = _listed(reader, limit=2, cursor=page["next_cursor"])
        assert [row["id"] for row in second_page["items"]] == expected_ids[1:]
        assert second_page["next_cursor"] is None
        assert {row["id"] for row in _listed(reader, kind="llm")["items"]} == {
            first["id"],
            second["id"],
        }
        assert [row["id"] for row in _listed(reader, kind="agent")["items"]] == [agent_id]
        assert [row["id"] for row in _listed(reader, enabled=False)["items"]] == [first["id"]]
        assert {row["id"] for row in _listed(reader, enabled=True)["items"]} == {
            second["id"],
            agent_id,
        }


def test_cursor_rejects_tampering_cross_principal_resource_and_filter_changes(
    postgres: Engine,
) -> None:
    with _client(postgres=postgres) as client:
        _create(client)
        _create(client)
        for name in ("alpha", "beta"):
            response = client.post(
                "/api/v1/datasets", json={"name": name, "kind": "llm"}, headers=_HEADERS
            )
            assert response.status_code == 201
        dataset_page = client.get("/api/v1/datasets", params={"limit": 1}, headers=_HEADERS)
        dataset_cursor = dataset_page.json()["next_cursor"]

    with _client("viewer", postgres=postgres) as reader:
        cursor = _listed(reader, kind="llm", enabled=True, limit=1)["next_cursor"]
        replacement = "A" if cursor[0] != "A" else "B"
        base = {"kind": "llm", "enabled": True, "cursor": cursor}
        for params in (
            base | {"cursor": replacement + cursor[1:]},
            base | {"kind": "agent"},
            base | {"enabled": False},
            base | {"cursor": dataset_cursor},
            base | {"cursor": ""},
        ):
            response = reader.get(_ROOT, params=params, headers=_HEADERS)
            assert response.status_code == 400
            assert response.json()["error"]["code"] == "INVALID_CURSOR"
    with _client("viewer", postgres=postgres, subject=UUID(int=6)) as other:
        response = other.get(_ROOT, params=base, headers=_HEADERS)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_CURSOR"


def test_parallel_creation_allocates_revisions_for_a_new_key(
    postgres: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    workers = 6
    gate = Barrier(workers, timeout=10)
    release = Event()
    first_pid: Future[int] = Future()
    original_audit = service.append_audit_event

    def hold_first_revision(session: Session, **attributes: object) -> None:
        if attributes["metadata"] == {"revision": 1} and not first_pid.done():
            first_pid.set_result(session.scalar(select(func.pg_backend_pid())))
            assert release.wait(timeout=12)
        original_audit(session, **attributes)

    monkeypatch.setattr(service, "append_audit_event", hold_first_revision)
    with _client(postgres=postgres) as client:

        def create() -> dict:
            gate.wait()
            return _create(client)

        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(create) for _ in range(workers)]
            try:
                pid = first_pid.result(timeout=8)
                blocked = text(
                    "SELECT EXISTS (SELECT 1 FROM pg_locks "
                    "WHERE locktype = 'advisory' AND NOT granted "
                    "AND :pid = ANY(pg_blocking_pids(pg_locks.pid)))"
                )
                deadline = monotonic() + 8
                with postgres.connect() as connection:
                    while not connection.scalar(blocked, {"pid": pid}):
                        if monotonic() >= deadline:
                            pytest.fail("No request waited for the first revision's advisory lock.")
                        release.wait(timeout=0.02)
            finally:
                release.set()
            results = [future.result(timeout=15) for future in futures]
    assert sorted(row["revision"] for row in results) == list(range(1, workers + 1))
    assert len({row["id"] for row in results}) == workers
    with Session(postgres) as session:
        assert session.scalar(select(func.count()).select_from(ModelConfig)) == workers
        assert session.scalar(select(func.count()).select_from(AuditEvent)) == workers


def test_disable_is_audited_once_and_preserves_other_revisions(postgres: Engine) -> None:
    disable_id = "disable-original"
    with _client(postgres=postgres) as client:
        old = _create(client)
        fresh = _create(client)
        path = f"{_ROOT}/{old['id']}:disable"
        first = client.post(path, json={}, headers=_HEADERS | {"X-Request-ID": disable_id})
        assert first.status_code == 200
        assert first.json()["disabled_at"].endswith("Z")
        assert first.json()["revision"] == old["revision"]
        replay = client.post(path, headers=_HEADERS | {"X-Request-ID": "disable-replay"})
        assert replay.status_code == 200
        assert replay.json() == first.json()
        assert client.post(f"{_ROOT}/{uuid4()}:disable", headers=_HEADERS).status_code == 404
        assert _listed(client, enabled=True)["items"] == [fresh]
    with Session(postgres) as session:
        event = session.scalars(
            select(AuditEvent).where(AuditEvent.action == "model_config.disabled")
        ).one()
        assert (str(event.resource_id), event.actor_id, event.request_id, event.resource_type) == (
            old["id"],
            _SUBJECT,
            disable_id,
            "model_config",
        )
        assert event.event_metadata == {"revision": 1, "enabled": False}
        assert session.scalar(select(func.count()).select_from(ModelConfig)) == 2


def test_audit_insert_failure_rolls_back_create_and_disable(
    postgres: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    original_audit = service.append_audit_event

    def insert_invalid_audit(session: Session, **attributes: object) -> None:
        original_audit(session, **(attributes | {"action": ""}))

    with _client(postgres=postgres) as client:
        existing = _create(client)
        with monkeypatch.context() as patch:
            patch.setattr(service, "append_audit_event", insert_invalid_audit)
            create = client.post(_ROOT, json=_BODY, headers=_HEADERS)
            disable = client.post(f"{_ROOT}/{existing['id']}:disable", headers=_HEADERS)
        for response in (create, disable):
            assert response.status_code == 500
            assert response.json()["error"]["code"] == "INTERNAL_ERROR"
        assert _listed(client)["items"] == [existing]
        assert _create(client)["revision"] == 2
    with Session(postgres) as session:
        assert session.scalar(select(func.count()).select_from(AuditEvent)) == 2


@pytest.mark.parametrize("parameter", ["api_key", "token", "url", "credential_ref", "code"])
def test_dangerous_parameters_never_reach_storage_or_logs(
    postgres: Engine,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
    parameter: str,
) -> None:
    secret = "SECRET_TEST_VALUE"
    with _client(postgres=postgres) as client:
        existing = _create(client)
        response = client.post(
            _ROOT,
            json=_BODY | {"config_key": "secret-test", "parameters": {parameter: secret}},
            headers=_HEADERS,
        )
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"
        assert secret not in response.text
        assert _TOKEN not in response.text
    output = capsys.readouterr()
    assert secret not in output.out + output.err + caplog.text
    assert _TOKEN not in output.out + output.err + caplog.text
    with Session(postgres) as session:
        config = session.scalars(select(ModelConfig)).one()
        assert str(config.id) == existing["id"]
        assert config.parameters == {}
        assert config.credential_ref is None
        audit = session.scalars(select(AuditEvent)).one()
        assert audit.event_metadata == {"revision": 1}
