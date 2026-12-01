"""T02 and T03 against isolated PostgreSQL 17 schemas."""

import hashlib
import json
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import monotonic
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.core.settings import Settings
from backend.app.db.models import AuditEvent, Dataset, DatasetItem, DatasetVersion
from backend.app.db.workspaces import LEGACY_WORKSPACE_ID
from backend.app.domain import datasets as service
from backend.app.main import create_app
from backend.app.schemas.datasets import DatasetCreate

pytestmark = pytest.mark.integration
_ROOT = "/api/v1/datasets"
_ACTOR = UUID(int=23)
_HEADER = {
    "Authorization": "Bearer test-only-integration-token",
    "X-Request-ID": "dataset-pg",
    "X-Workspace-ID": str(LEGACY_WORKSPACE_ID),
}
_NDJSON = _HEADER | {"Content-Type": "application/x-ndjson"}


def row(case_key: str) -> bytes:
    return json.dumps(
        {
            "case_key": case_key,
            "input": {"question": "问题"},
            "expectation": {"accepted_answers": ["回答"]},
            "tags": ["中文", "first"],
        },
        ensure_ascii=False,
    ).encode("utf-8")


@pytest.fixture
def pg(isolated_database: tuple[Settings, Engine], migrate: Callable[[str], None]) -> Engine:
    migrate("head")
    return isolated_database[1]


@pytest.fixture
def api(pg: Engine, isolated_database: tuple[Settings, Engine]) -> Iterator[TestClient]:
    settings, _ = isolated_database
    settings = Settings(
        app_env="test",
        log_level="ERROR",
        database_url=settings.database_url,
        cursor_signing_key="migration-test-only-signing-placeholder",
        dev_auth_token="test-only-integration-token",
        dev_auth_role="operator",
        dev_auth_subject_id=_ACTOR,
        dev_auth_workspace_id=LEGACY_WORKSPACE_ID,
    )
    with TestClient(create_app(settings=settings, enable_database_readiness=True)) as client:
        yield client


def create_version(engine: Engine, label: str) -> tuple[UUID, UUID]:
    with Session(engine, expire_on_commit=False) as session:
        dataset = service.create_dataset(
            session,
            DatasetCreate(name=label, kind="llm"),
            workspace_id=LEGACY_WORKSPACE_ID,
            actor_id=_ACTOR,
        )
        version = service.create_version(session, dataset.id, workspace_id=LEGACY_WORKSPACE_ID)
    return dataset.id, version.id


def import_path(dataset_id: UUID, version_id: UUID) -> str:
    return f"{_ROOT}/{dataset_id}/versions/{version_id}/items:import"


def db_items(engine: Engine, version_id: UUID) -> list[dict]:
    with Session(engine) as session:
        items = session.scalars(
            select(DatasetItem)
            .where(
                DatasetItem.dataset_version_id == version_id,
            )
            .order_by(DatasetItem.ordinal)
        )
        return [
            {
                "case_key": item.case_key,
                "ordinal": item.ordinal,
                "input": item.input,
                "expectation": item.expectation,
                "tags": item.tags,
            }
            for item in items
        ]


def stored_count(engine: Engine, version_id: UUID) -> int:
    with Session(engine) as session:
        return session.scalar(
            select(DatasetVersion.item_count).where(DatasetVersion.id == version_id)
        )


def test_t02_import_preview_atomic_errors_and_real_persisted_ordinals(
    pg: Engine, api: TestClient
) -> None:
    dataset_id, version_id = create_version(pg, "import")
    path = import_path(dataset_id, version_id)
    with Session(pg) as session:
        assert session.get(Dataset, dataset_id).created_by == _ACTOR

    duplicate = api.post(path, headers=_NDJSON, content=row("one") + b"\n" + row("one"))
    assert duplicate.status_code == 422
    assert duplicate.json()["error"]["details"] == [
        {"line": 2, "field": "case_key", "reason": "duplicate"}
    ]
    assert db_items(pg, version_id) == []
    assert stored_count(pg, version_id) == 0

    preview = api.post(path + "?dry_run=true", headers=_NDJSON, content=row("one"))
    assert preview.status_code == 200
    assert preview.json()["inserted_count"] == preview.json()["item_count"] == 0
    assert db_items(pg, version_id) == []
    assert stored_count(pg, version_id) == 0
    with Session(pg) as session:
        assert session.scalar(select(func.count()).select_from(AuditEvent)) == 0

    assert api.post(path, headers=_NDJSON, content=row("one")).json()["item_count"] == 1
    malformed = api.post(path, headers=_NDJSON, content=row("two") + b"\nbroken")
    assert malformed.status_code == 422
    assert malformed.json()["error"]["details"][0]["line"] == 2
    assert [item["case_key"] for item in db_items(pg, version_id)] == ["one"]

    bad_preview = api.post(
        path + "?dry_run=true", headers=_NDJSON, content=row("three") + b"\n" + row("one")
    )
    assert bad_preview.status_code == 422
    assert bad_preview.json()["error"]["details"] == [
        {"line": 2, "field": "case_key", "reason": "duplicate"}
    ]
    assert stored_count(pg, version_id) == 1

    added = api.post(path, headers=_NDJSON, content=row("two") + b"\r\n" + row("three"))
    assert added.status_code == 200
    assert added.json()["inserted_count"] == 2
    items = db_items(pg, version_id)
    assert [item["ordinal"] for item in items] == [0, 1, 2]
    assert len(items) == stored_count(pg, version_id) == 3


@pytest.mark.parametrize("content", [b"x" * (5 * 1024 * 1024 + 1), b"\n" * 1001])
def test_t02_real_version_keeps_no_items_after_limit_failure(
    pg: Engine, api: TestClient, content: bytes
) -> None:
    ds, ver = create_version(pg, "limits")
    result = api.post(import_path(ds, ver), headers=_NDJSON, content=content)
    assert result.status_code == 413
    assert result.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"
    assert db_items(pg, ver) == []
    assert stored_count(pg, ver) == 0


def test_t02_conflicting_name_and_postgresql_cursor_tie_break(pg: Engine, api: TestClient) -> None:
    with Session(pg) as session, session.begin():
        # now() is constant in a transaction; UUID is the only ordering tie-breaker.
        first = service.repository.add_dataset(
            session,
            name="same-time-a",
            kind="llm",
            description="",
            actor_id=_ACTOR,
            workspace_id=LEGACY_WORKSPACE_ID,
        )
        second = service.repository.add_dataset(
            session,
            name="same-time-b",
            kind="llm",
            description="",
            actor_id=_ACTOR,
            workspace_id=LEGACY_WORKSPACE_ID,
        )
        assert first.created_at == second.created_at
        expected = [str(value) for value in sorted((first.id, second.id), reverse=True)]
    duplicate = api.post(_ROOT, headers=_HEADER, json={"name": "same-time-a", "kind": "agent"})
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "DATASET_NAME_CONFLICT"
    page = api.get(_ROOT, headers=_HEADER, params={"limit": 1}).json()
    tail = api.get(_ROOT, headers=_HEADER, params={"cursor": page["next_cursor"]}).json()
    assert [item["id"] for item in page["items"] + tail["items"]] == expected


def test_t02_database_constraint_rolls_back_entire_batch(
    pg: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    ds, ver = create_version(pg, "rollback")
    original = service.repository.insert_items

    def break_last_row(session: Session, workspace_id: UUID, records: list[dict]) -> None:
        records[-1]["ordinal"] = -1
        original(session, workspace_id, records)

    monkeypatch.setattr(service.repository, "insert_items", break_last_row)
    with Session(pg) as session:
        with pytest.raises(service.DatasetError, match="DATASET_IMPORT_INVALID"):
            service.import_version(
                session,
                ds,
                ver,
                [row("one"), row("two")],
                workspace_id=LEGACY_WORKSPACE_ID,
                dry_run=False,
            )
        assert not session.in_transaction()
    assert db_items(pg, ver) == []
    assert stored_count(pg, ver) == 0


def race(
    engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
    first: Callable[[Session], object],
    second: Callable[[Session], object],
) -> tuple[object, object]:
    """Keep the first transaction on the dataset lock until PostgreSQL reports a waiter."""
    first_locked = Event()
    second_entered = Event()
    release_first = Event()
    original = service.repository.get_dataset
    pids: dict[str, int] = {}
    sessions: list[Session] = []

    def controlled_lock(
        session: Session, workspace_id: UUID, dataset_id: UUID, *, lock: bool = False
    ) -> Dataset | None:
        side = session.info["race_side"]
        if lock and side == "second":
            pids[side] = session.scalar(text("SELECT pg_backend_pid()"))
            second_entered.set()
        dataset = original(session, workspace_id, dataset_id, lock=lock)
        if lock and side == "first":
            pids[side] = session.scalar(text("SELECT pg_backend_pid()"))
            first_locked.set()
            assert release_first.wait(20), "Timed out holding the first transaction"
        return dataset

    monkeypatch.setattr(service.repository, "get_dataset", controlled_lock)

    def run(side: str, action: Callable[[Session], object]) -> object:
        with Session(engine, expire_on_commit=False, info={"race_side": side}) as session:
            sessions.append(session)
            try:
                return action(session)
            except service.DatasetError as error:
                assert not session.in_transaction()
                return error

    with ThreadPoolExecutor(max_workers=2) as pool:
        head = pool.submit(run, "first", first)
        try:
            assert first_locked.wait(10), "First transaction did not acquire the dataset lock"
            waiter = pool.submit(run, "second", second)
            assert second_entered.wait(10), "Second transaction did not reach the dataset lock"
            deadline = monotonic() + 8
            with engine.connect() as observer:
                while pids["first"] not in observer.scalar(
                    text("SELECT pg_blocking_pids(:pid)"),
                    {"pid": pids["second"]},
                ):
                    assert monotonic() < deadline, (
                        "PostgreSQL never reported the second transaction waiting"
                    )
                    release_first.wait(0.02)
        finally:
            release_first.set()
        outcome = head.result(timeout=10), waiter.result(timeout=10)
    assert len(sessions) == 2 and sessions[0] is not sessions[1]
    monkeypatch.setattr(service.repository, "get_dataset", original)
    return outcome


def test_t03_parallel_duplicate_import_rechecks_after_lock_and_keeps_no_partial_batch(
    pg: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ds, ver = create_version(pg, "duplicates")
    first, second = race(
        pg,
        monkeypatch,
        lambda session: service.import_version(
            session, ds, ver, [row("same")], workspace_id=LEGACY_WORKSPACE_ID, dry_run=False
        ),
        lambda session: service.import_version(
            session,
            ds,
            ver,
            [row("fresh"), row("same")],
            workspace_id=LEGACY_WORKSPACE_ID,
            dry_run=False,
        ),
    )
    assert first.inserted_count == 1
    assert isinstance(second, service.DatasetError)
    assert second.code == "DATASET_IMPORT_INVALID"
    assert second.issues[0].line == 2
    assert [item["case_key"] for item in db_items(pg, ver)] == ["same"]
    assert stored_count(pg, ver) == 1


@pytest.mark.parametrize("publish_first", [False, True])
def test_t03_import_publish_lock_order_checksum_and_immutability(
    pg: Engine,
    api: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    publish_first: bool,
) -> None:
    ds, ver = create_version(pg, "publish")
    with Session(pg) as session:
        service.import_version(
            session, ds, ver, [row("old")], workspace_id=LEGACY_WORKSPACE_ID, dry_run=False
        )

    def import_next(session: Session):
        return service.import_version(
            session,
            ds,
            ver,
            [row("one"), row("two")],
            workspace_id=LEGACY_WORKSPACE_ID,
            dry_run=False,
        )

    def publish(session: Session):
        return service.publish_version(
            session,
            ds,
            ver,
            workspace_id=LEGACY_WORKSPACE_ID,
            actor_id=_ACTOR,
            actor_kind="dev_bearer",
            request_id="first-publication",
        )

    if publish_first:
        published, imported = race(pg, monkeypatch, publish, import_next)
        assert isinstance(imported, service.DatasetError) and imported.code == "VERSION_IMMUTABLE"
    else:
        imported, published = race(pg, monkeypatch, import_next, publish)
        assert imported.inserted_count == 2

    items = db_items(pg, ver)
    assert [item["case_key"] for item in items] == (
        ["old"] if publish_first else ["old", "one", "two"]
    )
    canonical = json.dumps(items, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )
    assert published.checksum == hashlib.sha256(canonical).hexdigest()
    assert published.status == "published" and published.item_count == len(items)
    assert db_items(pg, ver) == items
    blocked = api.post(import_path(ds, ver), headers=_NDJSON, content=row("late"))
    assert blocked.status_code == 409
    assert blocked.json()["error"]["code"] == "VERSION_IMMUTABLE"
    preview = api.post(import_path(ds, ver) + "?dry_run=true", headers=_NDJSON, content=row("late"))
    assert preview.status_code == 409
    path = f"{_ROOT}/{ds}/versions/{ver}:publish"
    first = api.post(path, headers=_HEADER)
    assert first.status_code == 200
    assert first.json() == published.model_dump(mode="json")
    assert api.post(path, headers=_HEADER).json() == first.json()
    with Session(pg) as session:
        events = list(session.scalars(select(AuditEvent).where(AuditEvent.resource_id == ver)))
        assert len(events) == 1
        assert events[0].action == "dataset_version.published"
        assert events[0].actor_id == _ACTOR
        assert events[0].workspace_id == LEGACY_WORKSPACE_ID
        assert events[0].request_id == "first-publication"


def test_t03_failed_audit_insertion_rolls_back_publication(
    pg: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    ds, ver = create_version(pg, "atomic-publish")
    original = service.append_audit_event

    def bad_audit(session: Session, **event) -> None:
        event["request_id"] = ""
        original(session, **event)

    with Session(pg) as session:
        service.import_version(
            session, ds, ver, [row("sample")], workspace_id=LEGACY_WORKSPACE_ID, dry_run=False
        )
        monkeypatch.setattr(service, "append_audit_event", bad_audit)
        with pytest.raises(IntegrityError):
            service.publish_version(
                session,
                ds,
                ver,
                workspace_id=LEGACY_WORKSPACE_ID,
                actor_id=_ACTOR,
                actor_kind="dev_bearer",
                request_id="safe",
            )
        assert not session.in_transaction()
        version = session.get(DatasetVersion, ver)
        assert (
            version.status == "draft" and version.checksum is None and version.published_at is None
        )
        assert session.scalar(select(func.count()).select_from(AuditEvent)) == 0


def test_t03_archive_serializes_against_import_and_retains_history(
    pg: Engine,
    api: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ds, prior = create_version(pg, "archive")
    with Session(pg) as session:
        service.import_version(
            session, ds, prior, [row("historical")], workspace_id=LEGACY_WORKSPACE_ID, dry_run=False
        )
        service.publish_version(
            session,
            ds,
            prior,
            workspace_id=LEGACY_WORKSPACE_ID,
            actor_id=_ACTOR,
            actor_kind="dev_bearer",
            request_id="archive-test",
        )
        draft = service.create_version(session, ds, workspace_id=LEGACY_WORKSPACE_ID)
    archived, imported = race(
        pg,
        monkeypatch,
        lambda session: service.archive_dataset(session, ds, workspace_id=LEGACY_WORKSPACE_ID),
        lambda session: service.import_version(
            session,
            ds,
            draft.id,
            [row("blocked")],
            workspace_id=LEGACY_WORKSPACE_ID,
            dry_run=False,
        ),
    )
    assert archived.archived_at is not None
    assert isinstance(imported, service.DatasetError) and imported.code == "DATASET_ARCHIVED"
    assert db_items(pg, draft.id) == []
    path = f"{_ROOT}/{ds}/versions"
    response = api.get(path, headers=_HEADER)
    assert response.status_code == 200
    assert [(version["id"], version["status"]) for version in response.json()["items"]] == [
        (str(draft.id), "draft"),
        (str(prior), "published"),
    ]
    assert api.post(f"{path}/{prior}:publish", headers=_HEADER).status_code == 200
    assert (
        api.post(f"{path}/{draft.id}:publish", headers=_HEADER).json()["error"]["code"]
        == "DATASET_ARCHIVED"
    )
    assert api.post(path, headers=_HEADER).json()["error"]["code"] == "DATASET_ARCHIVED"


def test_t03_parallel_version_creation_allocates_serial_numbers(
    pg: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ds, _ = create_version(pg, "numbers")
    first, second = race(
        pg,
        monkeypatch,
        lambda session: service.create_version(session, ds, workspace_id=LEGACY_WORKSPACE_ID),
        lambda session: service.create_version(session, ds, workspace_id=LEGACY_WORKSPACE_ID),
    )
    assert [first.version_no, second.version_no] == [2, 3]
