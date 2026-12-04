"""HTTP contracts with an injected in-memory repository."""

import json
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError

from backend.app.api.security import Role, get_app_settings
from backend.app.core.settings import Settings
from backend.app.db.models import Dataset, DatasetItem, DatasetVersion
from backend.app.db.session import get_db_session
from backend.app.db.workspaces import LEGACY_WORKSPACE_ID
from backend.app.domain import datasets as service
from backend.app.main import create_app

_ROOT = "/api/v1/datasets"
_TOKEN = "test-only-dataset-credential"
_HEADERS = {
    "Authorization": f"Bearer {_TOKEN}",
    "X-Request-ID": "dataset-api-test",
    "X-Workspace-ID": str(LEGACY_WORKSPACE_ID),
}
_NDJSON = _HEADERS | {"Content-Type": "application/x-ndjson"}
_SUBJECT = UUID(int=1)


def settings(role: Role = "operator", subject: UUID = _SUBJECT) -> Settings:
    return Settings(
        app_env="test",
        database_url="postgresql://app@127.0.0.1/unit",
        cursor_signing_key="test-only-cursor-key",
        dev_auth_token=_TOKEN,
        dev_auth_role=role,
        dev_auth_subject_id=subject,
        dev_auth_workspace_id=LEGACY_WORKSPACE_ID,
    )


def sample(key: str = "faq-001") -> bytes:
    return json.dumps(
        {
            "case_key": key,
            "input": {"question": "测试"},
            "expectation": {"accepted_answers": ["可以"]},
        },
        ensure_ascii=False,
    ).encode()


class MemorySession:
    @contextmanager
    def begin(self) -> Iterator[None]:
        yield


class MemoryRepository:
    def __init__(self) -> None:
        self.datasets: dict[UUID, Dataset] = {}
        self.versions: dict[UUID, DatasetVersion] = {}
        self.items: list[DatasetItem] = []
        self.audit: list[dict] = []

    def add_dataset(self, session, **values):
        if any(
            row.workspace_id == values["workspace_id"] and row.name == values["name"]
            for row in self.datasets.values()
        ):
            error = RuntimeError()
            error.diag = SimpleNamespace(constraint_name="uq_datasets_workspace_id_name")
            raise IntegrityError(None, None, error)
        values["created_by"] = values.pop("actor_id")
        row = Dataset(id=uuid4(), created_at=datetime.now(UTC), **values)
        self.datasets[row.id] = row
        return row

    def get_dataset(self, session, workspace_id, dataset_id, *, lock=False):
        row = self.datasets.get(dataset_id)
        return row if row is not None and row.workspace_id == workspace_id else None

    def get_version(self, session, workspace_id, dataset_id, version_id, *, lock=False):
        row = self.versions.get(version_id)
        if row is not None and row.dataset_id == dataset_id and row.workspace_id == workspace_id:
            return row
        return None

    def add_version(self, session, workspace_id, dataset_id):
        number = max(
            (
                row.version_no
                for row in self.versions.values()
                if row.workspace_id == workspace_id and row.dataset_id == dataset_id
            ),
            default=0,
        )
        row = DatasetVersion(
            id=uuid4(),
            workspace_id=workspace_id,
            dataset_id=dataset_id,
            version_no=number + 1,
            status="draft",
            item_count=0,
        )
        self.versions[row.id] = row
        return row

    def list_datasets(self, session, *, workspace_id, kind, archived, before, limit):
        matching = [
            row
            for row in self.datasets.values()
            if row.workspace_id == workspace_id
            and (kind is None or row.kind == kind)
            and (archived is None or (row.archived_at is not None) == archived)
            and (before is None or (row.created_at, row.id) < before)
        ]
        return sorted(matching, key=lambda row: (row.created_at, row.id), reverse=True)[:limit]

    def list_versions(self, session, workspace_id, dataset_id, *, before, limit):
        matching = [
            row
            for row in self.versions.values()
            if row.workspace_id == workspace_id
            and row.dataset_id == dataset_id
            and (before is None or row.version_no < before)
        ]
        return sorted(matching, key=lambda row: row.version_no, reverse=True)[:limit]

    def existing_keys(self, session, workspace_id, version_id, keys):
        return {
            row.case_key
            for row in self.items
            if row.workspace_id == workspace_id
            and row.dataset_version_id == version_id
            and row.case_key in keys
        }

    def item_inventory(self, session, workspace_id, version_id):
        ordinals = [row.ordinal for row in self.ordered_items(session, workspace_id, version_id)]
        return len(ordinals), max(ordinals, default=-1) + 1

    def insert_items(self, session, workspace_id, rows):
        self.items.extend(DatasetItem(workspace_id=workspace_id, **row) for row in rows)

    def ordered_items(self, session, workspace_id, version_id):
        return iter(
            sorted(
                (
                    row
                    for row in self.items
                    if row.workspace_id == workspace_id and row.dataset_version_id == version_id
                ),
                key=lambda row: row.ordinal,
            )
        )


@pytest.fixture
def client_db(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[TestClient, MemoryRepository]]:
    repository = MemoryRepository()
    monkeypatch.setattr(service, "repository", repository)
    monkeypatch.setattr(
        "backend.app.api.workspace.workspace_exists",
        lambda session, workspace_id: workspace_id == LEGACY_WORKSPACE_ID,
    )
    monkeypatch.setattr(
        service, "append_audit_event", lambda session, **values: repository.audit.append(values)
    )
    app = create_app(settings=settings())
    app.dependency_overrides[get_db_session] = MemorySession
    with TestClient(app) as client:
        yield client, repository


def create(client: TestClient, name: str = "Example", kind: str = "llm") -> str:
    response = client.post(_ROOT, json={"name": name, "kind": kind}, headers=_HEADERS)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def draft(client: TestClient, dataset_id: str) -> str:
    response = client.post(f"{_ROOT}/{dataset_id}/versions", headers=_HEADERS)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def import_path(dataset_id: str, version_id: str) -> str:
    return f"{_ROOT}/{dataset_id}/versions/{version_id}/items:import"


def assert_error(response, status: int, code: str) -> dict:
    assert response.status_code == status, response.text
    error = response.json()["error"]
    assert error["code"] == code
    assert error["request_id"] == response.headers["X-Request-ID"] == "dataset-api-test"
    return error


def test_create_normalizes_input_uses_authenticated_subject_and_detects_duplicate(client_db):
    client, repo = client_db
    dataset_id = create(client, "  Example  ", " llm ")
    assert repo.datasets[UUID(dataset_id)].created_by == _SUBJECT
    assert repo.datasets[UUID(dataset_id)].name == "Example"
    response = client.post(_ROOT, headers=_HEADERS, json={"name": "Example", "kind": "llm"})
    assert_error(response, 409, "DATASET_NAME_CONFLICT")


@pytest.mark.parametrize(
    "payload",
    [
        {"name": None, "kind": "llm"},
        {"name": "  ", "kind": "llm"},
        {"name": "Example", "kind": "llm", "created_by": str(_SUBJECT)},
        {"name": "Example", "kind": "llm", "description": None},
    ],
)
def test_creation_rejects_invalid_fields(client_db, payload):
    client, repo = client_db
    assert_error(client.post(_ROOT, json=payload, headers=_HEADERS), 422, "VALIDATION_ERROR")
    assert not repo.datasets


def test_dataset_filtering_signed_pagination_and_scope(client_db):
    client, _ = client_db
    a, b = create(client, "first"), create(client, "second")
    c = create(client, "agent", "agent")
    assert client.post(f"{_ROOT}/{c}:archive", headers=_HEADERS).status_code == 200
    first = client.get(_ROOT, headers=_HEADERS, params={"kind": "llm", "limit": 1}).json()
    assert [row["id"] for row in first["items"]] == [b]
    cursor = first["next_cursor"]
    second = client.get(
        _ROOT, headers=_HEADERS, params={"kind": "llm", "limit": 1, "cursor": cursor}
    )
    assert [row["id"] for row in second.json()["items"]] == [a]
    assert second.json()["next_cursor"] is None
    assert [
        row["id"]
        for row in client.get(_ROOT, headers=_HEADERS, params={"archived": "true"}).json()["items"]
    ] == [c]
    assert_error(
        client.get(_ROOT, headers=_HEADERS, params={"cursor": cursor}), 400, "INVALID_CURSOR"
    )
    tampered = ("A" if cursor[0] != "A" else "B") + cursor[1:]
    assert_error(
        client.get(_ROOT, headers=_HEADERS, params={"kind": "llm", "cursor": tampered}),
        400,
        "INVALID_CURSOR",
    )
    client.app.dependency_overrides[get_app_settings] = lambda: settings(subject=UUID(int=2))
    assert_error(
        client.get(_ROOT, headers=_HEADERS, params={"kind": "llm", "cursor": cursor}),
        400,
        "INVALID_CURSOR",
    )


def test_versions_are_numbered_paginated_and_bound_to_dataset(client_db):
    client, _ = client_db
    a, b = create(client, "first"), create(client, "second")
    v1, _ = draft(client, a), draft(client, a)
    fields = client.get(f"{_ROOT}/{a}/versions?limit=1", headers=_HEADERS).json()
    assert fields["items"][0]["version_no"] == 2
    assert fields["items"][0]["status"] == "draft"
    assert fields["items"][0]["checksum"] is None
    cursor = fields["next_cursor"]
    assert_error(
        client.get(f"{_ROOT}/{b}/versions", headers=_HEADERS, params={"cursor": cursor}),
        400,
        "INVALID_CURSOR",
    )
    second = client.get(f"{_ROOT}/{a}/versions", headers=_HEADERS, params={"cursor": cursor}).json()
    assert [row["id"] for row in second["items"]] == [v1]
    for path, headers, content in [
        (import_path(b, v1), _NDJSON, sample()),
        (f"{_ROOT}/{b}/versions/{v1}:publish", _HEADERS, b""),
    ]:
        assert_error(client.post(path, headers=headers, content=content), 404, "RESOURCE_NOT_FOUND")


@pytest.mark.parametrize("body", [b"null", b'{"version_no":2}', b"[]"])
def test_version_creation_body_must_be_empty_object_or_omitted(client_db, body):
    client, _ = client_db
    dataset_id = create(client)
    response = client.post(
        f"{_ROOT}/{dataset_id}/versions",
        content=body,
        headers=_HEADERS | {"Content-Type": "application/json"},
    )
    assert_error(response, 422, "VALIDATION_ERROR")


@pytest.mark.parametrize(("role", "status"), [("viewer", 403), ("operator", 201), ("admin", 201)])
def test_write_permissions_use_existing_role_dependencies(client_db, role, status):
    client, _ = client_db
    client.app.dependency_overrides[get_app_settings] = lambda: settings(role)
    response = client.post(_ROOT, headers=_HEADERS, json={"name": "permissions", "kind": "llm"})
    assert response.status_code == status
    assert client.get(_ROOT, headers=_HEADERS).status_code == 200


def test_preview_uses_query_and_does_not_write_then_imports_mixed_line_endings(client_db):
    client, repo = client_db
    dataset_id = create(client)
    version_id = draft(client, dataset_id)
    path = import_path(dataset_id, version_id)
    body = sample("one") + b"\r\n" + sample("two") + b"\n" + sample("three")
    preview = client.post(path + "?dry_run=true", headers=_NDJSON, content=body)
    assert preview.json() == {
        "version_id": version_id,
        "dry_run": True,
        "valid_count": 3,
        "inserted_count": 0,
        "item_count": 0,
    }
    assert repo.items == []
    assert repo.audit == []
    result = client.post(path, headers=_NDJSON, content=body)
    assert result.json()["inserted_count"] == 3
    assert [(row.case_key, row.ordinal) for row in repo.items] == [
        ("one", 0),
        ("two", 1),
        ("three", 2),
    ]
    assert_error(
        client.post(path + "?dry_run=true", headers=_NDJSON, content=sample("two")),
        422,
        "DATASET_IMPORT_INVALID",
    )


@pytest.mark.parametrize(
    ("tail", "field", "reason"),
    [
        (b"not json", "body", "invalid_json"),
        (b"", "body", "empty"),
        (b"\xff", "body", "invalid_utf8"),
        (sample(), "case_key", "duplicate"),
        (b'{"case_key":2,"input":{"question":"secret"}}', "case_key", "string_type"),
        (sample()[:-1] + b',"dry_run":true}', "body", "extra_forbidden"),
    ],
)
def test_invalid_second_line_is_safe_and_atomic(client_db, tail, field, reason):
    client, repo = client_db
    dataset_id = create(client)
    path = import_path(dataset_id, draft(client, dataset_id))
    response = client.post(path, headers=_NDJSON, content=sample() + b"\n" + tail + b"\n")
    assert assert_error(response, 422, "DATASET_IMPORT_INVALID")["details"] == [
        {"line": 2, "field": field, "reason": reason}
    ]
    assert repo.items == []
    assert "secret" not in response.text


@pytest.mark.parametrize(
    "chunks",
    [
        [b"x" * (1024 * 1024)] * 5 + [b"x"],
        [sample() + b"\n"] * 1001,
    ],
)
def test_actual_stream_limits_without_content_length(client_db, chunks):
    client, repo = client_db
    dataset_id = create(client)
    path = import_path(dataset_id, draft(client, dataset_id))
    request = client.build_request("POST", path, headers=_NDJSON, content=iter(chunks))
    assert "content-length" not in request.headers
    assert_error(client.send(request), 413, "PAYLOAD_TOO_LARGE")
    assert repo.items == []


def test_json_content_type_is_rejected(client_db):
    client, _ = client_db
    dataset_id = create(client)
    path = import_path(dataset_id, draft(client, dataset_id))
    assert_error(client.post(path, headers=_HEADERS, json=[]), 415, "UNSUPPORTED_MEDIA_TYPE")


@pytest.mark.parametrize(
    ("expectation", "accepted"),
    [
        ({"numeric": {"value": "0.0000000000000000000001"}}, True),
        ({"numeric": {"value": "1", "rel_tol": "-0.01"}}, False),
        ({"numeric": {"value": 1.2}}, False),
        ({"json": {"value": None}}, True),
        ({"accepted_answers": None}, False),
        ({"numeric": {"value": "NaN"}}, False),
    ],
)
def test_llm_expectations_use_strict_shapes_and_decimal_validation(
    client_db, expectation, accepted
):
    client, _ = client_db
    dataset_id = create(client)
    path = import_path(dataset_id, draft(client, dataset_id))
    row = json.loads(sample())
    row["expectation"] = expectation
    response = client.post(path, headers=_NDJSON, content=json.dumps(row))
    assert response.status_code == (200 if accepted else 422)


def test_agent_accepts_top_level_structure_without_inventing_dsl(client_db):
    client, repo = client_db
    dataset_id = create(client, kind="agent")
    path = import_path(dataset_id, draft(client, dataset_id))
    row = {
        "case_key": "agent",
        "input": {"task": "查询订单", "fixture_key": "orders"},
        "expectation": {
            "completion_assertions": [{"future": True}],
            "allowed_tool_paths": [["future"]],
        },
    }
    response = client.post(path, headers=_NDJSON, content=json.dumps(row))
    assert response.status_code == 200
    assert repo.items[0].expectation == row["expectation"]


def test_publish_is_idempotent_and_archive_retains_history(client_db):
    client, repo = client_db
    ds = create(client)
    active, other = draft(client, ds), draft(client, ds)
    prefix = f"{_ROOT}/{ds}/versions"
    url = f"{prefix}/{active}:publish"
    assert_error(client.post(url, headers=_HEADERS), 422, "DATASET_VERSION_EMPTY")
    assert (
        client.post(import_path(ds, active), headers=_NDJSON, content=sample()).status_code == 200
    )
    first = client.post(url, headers=_HEADERS).json()
    assert first == client.post(url, headers=_HEADERS).json()
    assert first["status"] == "published"
    assert repo.audit[0]["actor_id"] == _SUBJECT
    assert len(repo.audit) == 1
    assert_error(
        client.post(import_path(ds, active), headers=_NDJSON, content=sample()),
        409,
        "VERSION_IMMUTABLE",
    )
    archived = client.post(f"{_ROOT}/{ds}:archive", headers=_HEADERS).json()
    assert archived["archived_at"] is not None
    assert client.post(f"{_ROOT}/{ds}:archive", headers=_HEADERS).json() == archived
    assert client.post(url, headers=_HEADERS).json() == first
    assert_error(client.post(prefix, headers=_HEADERS), 409, "DATASET_ARCHIVED")
    assert_error(
        client.post(f"{prefix}/{other}:publish", headers=_HEADERS), 409, "DATASET_ARCHIVED"
    )
    assert_error(
        client.post(import_path(ds, other) + "?dry_run=true", headers=_NDJSON, content=sample()),
        409,
        "DATASET_ARCHIVED",
    )
    assert client.get(prefix, headers=_HEADERS).json()["items"][1] == first


def test_openapi_declares_seven_protected_operations_and_ndjson_examples(client_db):
    client, _ = client_db
    schema = client.get("/openapi.json").json()
    routes = {
        path: tuple(value) for path, value in schema["paths"].items() if path.startswith(_ROOT)
    }
    assert sum(map(len, routes.values())) == 7
    operation = schema["paths"][f"{_ROOT}/{{dataset_id}}/versions/{{version_id}}/items:import"][
        "post"
    ]
    assert operation["security"] == [{"BearerAuth": []}, {"SessionCookie": []}]
    assert next(p for p in operation["parameters"] if p["name"] == "dry_run")["in"] == "query"
    body = operation["requestBody"]["content"]
    assert set(body) == {"application/x-ndjson"}
    for example in body["application/x-ndjson"]["examples"].values():
        assert json.loads(example["value"])["case_key"]
