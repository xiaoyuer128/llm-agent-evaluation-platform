"""V1-12: workspace authorization and resource boundaries on PostgreSQL 17."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import Engine, delete, inspect, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.api.workspace import get_authorized_workspace_id
from backend.app.core.settings import Settings
from backend.app.db.models import (
    AuditEvent,
    Dataset,
    DatasetItem,
    DatasetVersion,
    ModelConfig,
    Workspace,
)
from backend.app.db.workspaces import LEGACY_WORKSPACE_ID
from backend.app.main import create_app

pytestmark = pytest.mark.integration
_A = LEGACY_WORKSPACE_ID
_B = UUID("abbc453c-7240-4d67-a4b7-0fa512243592")
_ACTOR = UUID(int=4242)
_TOKEN = "workspace-isolation-test-token"
_REQUEST = "workspace-isolation-test"
_DATASETS = "/api/v1/datasets"
_MODELS = "/api/v1/model-configs"
_FAKE = {
    "config_key": "shared",
    "kind": "llm",
    "adapter_key": "fake",
    "provider": "fake",
    "model_name": "echo",
    "provider_endpoint_ref": "fake",
}
_NDJSON = b'{"case_key":"one","input":{"question":"x"},"expectation":{"accepted_answers":["x"]}}'


@pytest.fixture
def pg_workspaces(
    isolated_database: tuple[Settings, Engine], migrate: Callable[[str], None]
) -> Engine:
    migrate("head")
    _, engine = isolated_database
    with engine.begin() as connection:
        connection.execute(
            Workspace.__table__.insert().values(id=_B, slug="workspace-b", name="Workspace B")
        )
    return engine


def _headers(workspace: UUID = _A, **extra: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {_TOKEN}",
        "X-Request-ID": _REQUEST,
        "X-Workspace-ID": str(workspace),
    } | extra


@contextmanager
def _client(
    pg: Engine, *, allow: UUID = _A, configured: UUID | None = _A, production: bool = False
) -> Iterator[TestClient]:
    settings = Settings(
        app_env="production" if production else "test",
        database_url=pg.url.render_as_string(hide_password=False),
        cursor_signing_key="test-only-workspace-signing-key",
        dev_auth_token=None if production else _TOKEN,
        dev_auth_role=None if production else "admin",
        dev_auth_subject_id=None if production else _ACTOR,
        dev_auth_workspace_id=configured,
    )
    app = create_app(settings=settings, enable_database_readiness=True)
    if allow != _A:
        # Override only the membership source. The actual header, principal,
        # resource SQL, and transaction boundary still run on the real database.
        app.dependency_overrides[get_authorized_workspace_id] = lambda: allow
    with TestClient(app) as client:
        yield client


def _create_dataset(api: TestClient, workspace: UUID, name: str = "Shared") -> str:
    result = api.post(_DATASETS, headers=_headers(workspace), json={"name": name, "kind": "llm"})
    assert result.status_code == 201, result.text
    assert "workspace_id" not in result.json()
    return result.json()["id"]


def _create_version(api: TestClient, workspace: UUID, dataset_id: str) -> str:
    result = api.post(f"{_DATASETS}/{dataset_id}/versions", headers=_headers(workspace))
    assert result.status_code == 201, result.text
    return result.json()["id"]


def _create_model(api: TestClient, workspace: UUID) -> dict:
    result = api.post(_MODELS, json=_FAKE, headers=_headers(workspace))
    assert result.status_code == 201, result.text
    assert "workspace_id" not in result.json()
    return result.json()


def _list(api: TestClient, path: str, workspace: UUID, **params: str | int) -> dict:
    result = api.get(path, headers=_headers(workspace), params=params)
    assert result.status_code == 200, result.text
    assert set(result.json()) == {"items", "next_cursor"}
    return result.json()


def _assert_error(result, status: int, code: str) -> None:
    assert result.status_code == status, result.text
    assert result.json()["error"]["code"] == code
    assert result.json()["error"]["request_id"] == result.headers["X-Request-ID"] == _REQUEST


def test_workspace_header_is_required_and_cannot_grant_access(pg_workspaces: Engine) -> None:
    with _client(pg_workspaces) as api:
        absent = {name: val for name, val in _headers().items() if name != "X-Workspace-ID"}
        _assert_error(api.get(_DATASETS, headers=absent), 422, "VALIDATION_ERROR")
        malformed = _headers() | {"X-Workspace-ID": "not-a-uuid"}
        _assert_error(api.get(_MODELS, headers=malformed), 422, "VALIDATION_ERROR")
        duplicate = [*_headers().items(), ("X-Workspace-ID", str(_A))]
        _assert_error(api.get(_DATASETS, headers=duplicate), 422, "VALIDATION_ERROR")
        for scope in (_B, uuid4()):
            _assert_error(api.get(_DATASETS, headers=_headers(scope)), 404, "RESOURCE_NOT_FOUND")
        assert _list(api, _DATASETS, _A) == {"items": [], "next_cursor": None}
    with _client(pg_workspaces, configured=None) as api:
        _assert_error(api.get(_DATASETS, headers=_headers()), 404, "RESOURCE_NOT_FOUND")
    unknown = uuid4()
    with _client(pg_workspaces, configured=unknown) as api:
        _assert_error(api.get(_DATASETS, headers=_headers(unknown)), 404, "RESOURCE_NOT_FOUND")
    with _client(pg_workspaces, configured=None, production=True) as api:
        _assert_error(api.get(_DATASETS, headers=_headers()), 401, "INVALID_TOKEN")
    with pytest.raises(ValidationError, match="DEV_AUTH_WORKSPACE_ID"):
        Settings(
            app_env="production",
            database_url=pg_workspaces.url.render_as_string(hide_password=False),
            cursor_signing_key="test-only-key",
            dev_auth_workspace_id=_A,
        )
    with Session(pg_workspaces) as session:
        assert set(session.scalars(select(Workspace.id))) == {_A, _B}


def test_datasets_versions_models_and_audit_are_scoped(pg_workspaces: Engine) -> None:
    with _client(pg_workspaces) as a, _client(pg_workspaces, allow=_B) as b:
        da, db = _create_dataset(a, _A), _create_dataset(b, _B)
        va, vb = _create_version(a, _A, da), _create_version(b, _B, db)
        ma, mb = _create_model(a, _A), _create_model(b, _B)
        assert ma["revision"] == mb["revision"] == 1
        assert [row["id"] for row in _list(a, _DATASETS, _A)["items"]] == [da]
        assert [row["id"] for row in _list(b, _DATASETS, _B)["items"]] == [db]
        assert [row["id"] for row in _list(a, _MODELS, _A)["items"]] == [ma["id"]]
        assert [row["id"] for row in _list(b, _MODELS, _B)["items"]] == [mb["id"]]
        assert _list(a, f"{_DATASETS}/{da}/versions", _A)["items"][0]["id"] == va
        assert _list(b, f"{_DATASETS}/{db}/versions", _B)["items"][0]["id"] == vb

        expected_missing = a.get(f"{_DATASETS}/{uuid4()}/versions", headers=_headers())
        foreign = a.get(f"{_DATASETS}/{db}/versions", headers=_headers())
        _assert_error(foreign, 404, "RESOURCE_NOT_FOUND")
        assert foreign.json() == expected_missing.json()
        _assert_error(
            b.get(f"{_DATASETS}/{da}/versions", headers=_headers(_B)), 404, "RESOURCE_NOT_FOUND"
        )
        for path, kwargs in (
            (f"{_DATASETS}/{db}/versions", {}),
            (f"{_DATASETS}/{db}:archive", {}),
            (f"{_DATASETS}/{db}/versions/{vb}:publish", {}),
            (f"{_DATASETS}/{da}/versions/{vb}:publish", {}),
            (
                f"{_DATASETS}/{da}/versions/{vb}/items:import",
                {
                    "content": _NDJSON,
                    "headers": _headers(**{"Content-Type": "application/x-ndjson"}),
                },
            ),
            (f"{_MODELS}/{mb['id']}:disable", {}),
        ):
            _assert_error(
                a.post(path, **({"headers": _headers()} | kwargs)), 404, "RESOURCE_NOT_FOUND"
            )
        assert _create_model(a, _A)["revision"] == 2
        assert b.post(f"{_MODELS}/{mb['id']}:disable", headers=_headers(_B)).status_code == 200
        assert (
            b.post(
                f"{_DATASETS}/{db}/versions/{vb}/items:import",
                content=_NDJSON,
                headers=_headers(_B, **{"Content-Type": "application/x-ndjson"}),
            ).status_code
            == 200
        )
        assert (
            b.post(f"{_DATASETS}/{db}/versions/{vb}:publish", headers=_headers(_B)).status_code
            == 200
        )

    with Session(pg_workspaces) as session:
        assert session.get(Dataset, UUID(db)).archived_at is None
        assert session.get(DatasetVersion, UUID(va)).status == "draft"
        assert session.get(DatasetVersion, UUID(vb)).status == "published"
        row = session.scalars(select(DatasetItem)).one()
        assert (row.workspace_id, row.dataset_version_id) == (_B, UUID(vb))
        assert session.get(ModelConfig, UUID(ma["id"])).disabled_at is None
        assert session.get(ModelConfig, UUID(mb["id"])).disabled_at is not None
        published = session.scalars(
            select(AuditEvent).where(AuditEvent.action == "dataset_version.published")
        ).one()
        assert (published.workspace_id, published.actor_id, published.request_id) == (
            _B,
            _ACTOR,
            _REQUEST,
        )
        events = session.scalars(
            select(AuditEvent).where(AuditEvent.resource_type == "model_config")
        ).all()
        configs = {cfg.id: cfg.workspace_id for cfg in session.scalars(select(ModelConfig))}
        assert len(events) == 4
        assert all(configs[event.resource_id] == event.workspace_id for event in events)


def test_all_cursors_bind_workspace_even_for_the_same_principal(pg_workspaces: Engine) -> None:
    with _client(pg_workspaces) as a, _client(pg_workspaces, allow=_B) as b:
        da, db = _create_dataset(a, _A), _create_dataset(b, _B)
        for client, workspace, dataset_id in ((a, _A, da), (b, _B, db)):
            _create_dataset(client, workspace, "Second")
            _create_model(client, workspace)
            _create_model(client, workspace)
            _create_version(client, workspace, dataset_id)
            _create_version(client, workspace, dataset_id)

        for route_a, route_b in (
            (_DATASETS, _DATASETS),
            (_MODELS, _MODELS),
            (f"{_DATASETS}/{da}/versions", f"{_DATASETS}/{db}/versions"),
        ):
            cursor = _list(b, route_b, _B, limit=1)["next_cursor"]
            assert isinstance(cursor, str)
            _assert_error(
                a.get(route_a, headers=_headers(), params={"cursor": cursor}), 400, "INVALID_CURSOR"
            )
            own_cursor = _list(a, route_a, _A, limit=1)["next_cursor"]
            assert _list(a, route_a, _A, limit=1, cursor=own_cursor)["next_cursor"] is None
            tampered = ("B" if own_cursor[0] == "A" else "A") + own_cursor[1:]
            _assert_error(
                a.get(route_a, headers=_headers(), params={"cursor": tampered}),
                400,
                "INVALID_CURSOR",
            )

        for endpoint in (_DATASETS, _MODELS):
            cursor = _list(a, endpoint, _A, kind="llm", limit=1)["next_cursor"]
            _assert_error(
                a.get(endpoint, headers=_headers(), params={"kind": "agent", "cursor": cursor}),
                400,
                "INVALID_CURSOR",
            )


def test_database_rejects_cross_workspace_insert_and_reassignment(pg_workspaces: Engine) -> None:
    ds, version, item = Dataset.__table__, DatasetVersion.__table__, DatasetItem.__table__
    with pg_workspaces.begin() as connection:
        dataset_id = connection.scalar(
            ds.insert()
            .values(
                workspace_id=_A,
                name="parent",
                kind="llm",
                description="",
                created_by=_ACTOR,
            )
            .returning(ds.c.id)
        )
        version_id = connection.scalar(
            version.insert()
            .values(
                workspace_id=_A,
                dataset_id=dataset_id,
                version_no=1,
            )
            .returning(version.c.id)
        )
        value = {
            "dataset_version_id": version_id,
            "case_key": "a",
            "ordinal": 0,
            "input": {"question": "a"},
            "expectation": {"accepted_answers": ["a"]},
        }
        item_id = connection.scalar(
            item.insert().values(workspace_id=_A, **value).returning(item.c.id)
        )
        empty_version_id = connection.scalar(
            version.insert()
            .values(workspace_id=_A, dataset_id=dataset_id, version_no=2)
            .returning(version.c.id)
        )
        connection.execute(
            ds.insert().values(
                workspace_id=_B, name="other-parent", kind="llm", description="", created_by=_ACTOR
            )
        )
        checks = (
            (
                version.insert().values(workspace_id=_B, dataset_id=dataset_id, version_no=3),
                "fk_dataset_versions_workspace_datasets",
            ),
            (
                update(version).where(version.c.id == empty_version_id).values(workspace_id=_B),
                "fk_dataset_versions_workspace_datasets",
            ),
            (
                item.insert().values(workspace_id=_B, **value),
                "fk_dataset_items_workspace_dataset_versions",
            ),
            (
                update(item).where(item.c.id == item_id).values(workspace_id=_B),
                "fk_dataset_items_workspace_dataset_versions",
            ),
            (delete(Workspace).where(Workspace.id == _B), "fk_datasets_workspace_id_workspaces"),
        )
        for statement, constraint in checks:
            with pytest.raises(IntegrityError) as caught, connection.begin_nested():
                connection.execute(statement)
            assert caught.value.orig.sqlstate == "23503"
            assert caught.value.orig.diag.constraint_name == constraint


@pytest.mark.parametrize("table", ["datasets", "model_configs"])
def test_cursor_order_has_workspace_leading_postgresql_index(
    pg_workspaces: Engine, table: str
) -> None:
    with pg_workspaces.begin() as connection:
        index_name = f"ix_{table}_workspace_created_at"
        index = {row["name"]: row for row in inspect(connection).get_indexes(table)}[index_name]
        assert index["column_names"] == ["workspace_id", "created_at", "id"]
        # On empty fixtures PostgreSQL can prefer a sequential scan. Disable it
        # locally to verify that the scoped keyset and sort can use this index.
        connection.execute(text("SET LOCAL enable_seqscan = off"))
        query = text(
            f"EXPLAIN (FORMAT JSON) SELECT id, created_at FROM {table} "
            "WHERE workspace_id = :scope AND (created_at, id) < (now(), :position) "
            "ORDER BY created_at DESC, id DESC LIMIT 5"
        )
        assert index_name in str(connection.scalar(query, {"scope": _A, "position": uuid4()}))
