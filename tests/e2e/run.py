"""Run FastAPI against a disposable PostgreSQL 17 schema for npm run e2e."""

import os
import secrets
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from threading import Thread
from uuid import uuid4

import uvicorn
from alembic.config import Config
from sqlalchemy import Connection, text
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema, DropSchema

from alembic import command
from backend.app.core.settings import Settings
from backend.app.db.models import Dataset, Workspace, WorkspaceMember
from backend.app.db.session import create_database_engine
from backend.app.domain.accounts import provision_user
from backend.app.main import create_app
from tests.integration.conftest import _assert_destination, _test_url


def seed(connection: Connection) -> dict[str, str]:
    password = secrets.token_urlsafe(32)
    primary, secondary = uuid4(), uuid4()
    with Session(connection) as session:
        with session.begin():
            session.add_all(
                [
                    Workspace(id=primary, name="主空间", slug="primary"),
                    Workspace(id=secondary, name="对照空间", slug="secondary"),
                ]
            )
        users = {
            name: provision_user(
                session,
                primary,
                name,
                password,
                host_admin=None if name == "admin" else ("admin", password),
                request_id="e2e-setup",
            )
            for name in ("admin", "operator", "viewer", "revocable", "empty")
        }
        with session.begin():
            for name in ("operator", "viewer", "revocable"):
                session.add(
                    WorkspaceMember(
                        workspace_id=primary,
                        user_id=users[name],
                        role="viewer" if name == "viewer" else "operator",
                    )
                )
            for name in ("operator", "admin"):
                session.add(WorkspaceMember(workspace_id=secondary, user_id=users[name], role=name))
            for workspace, name in ((primary, "主空间工单"), (secondary, "对照工单")):
                session.add(
                    Dataset(
                        workspace_id=workspace,
                        name=name,
                        description="仅在本工作空间可见",
                        kind="llm",
                        created_by=users["admin"],
                    )
                )
    return {
        "E2E_PASSWORD": password,
        "E2E_PRIMARY": str(primary),
        "E2E_SECONDARY": str(secondary),
        "E2E_REVOCABLE": str(users["revocable"]),
    }


@contextmanager
def isolated_database() -> Iterator[tuple[Settings, dict[str, str]]]:
    url = _test_url()
    if url.host not in {"127.0.0.1", "::1"} or url.query or os.getenv("PGSERVICE"):
        raise SystemExit("Use a loopback TEST_DATABASE_URL with no service or query overrides.")
    assert url.database is not None
    os.environ.pop("PGHOSTADDR", None)
    schema = f"e2e_{uuid4().hex}"
    settings = Settings(
        app_env="test",
        log_level="WARNING",
        database_url=url.update_query_dict({"options": f"-csearch_path={schema}"}).render_as_string(
            hide_password=False
        ),
        dev_auth_token=None,
        dev_auth_role=None,
        dev_auth_subject_id=None,
        dev_auth_workspace_id=None,
        cursor_signing_key=secrets.token_urlsafe(32),
        auth_allowed_origins=("http://127.0.0.1:5174",),
        auth_rate_limit_key=secrets.token_urlsafe(32),
    )
    engine = create_database_engine(settings)
    try:
        with engine.begin() as connection:
            _assert_destination(connection, url.database)
            connection.execute(CreateSchema(schema))
            if connection.scalar(text("SELECT current_schema()")) != schema:
                raise SystemExit("Refusing to migrate outside the isolated schema.")
            config = Config("alembic.ini")
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
            accounts = seed(connection)
        try:
            yield settings, accounts
        finally:
            with engine.begin() as connection:
                _assert_destination(connection, url.database)
                connection.execute(DropSchema(schema, cascade=True))
    finally:
        engine.dispose()


@contextmanager
def serve_api(settings: Settings) -> Iterator[None]:
    server = uvicorn.Server(
        uvicorn.Config(
            create_app(settings=settings, enable_database_readiness=True),
            host="127.0.0.1",
            port=8013,
            proxy_headers=False,
            access_log=False,
            log_level="warning",
        )
    )
    thread = Thread(target=server.run)
    thread.start()
    try:
        deadline = time.monotonic() + 20
        while not server.started:
            if not thread.is_alive() or time.monotonic() > deadline:
                raise SystemExit("FastAPI test server did not start on 127.0.0.1:8013.")
            time.sleep(0.05)
        yield
    finally:
        server.should_exit = True
        thread.join()


def main() -> int:
    # Keep cleanup in the parent process even when Playwright kills Vite on Windows.
    with isolated_database() as (settings, accounts), serve_api(settings):
        env = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith(("PG", "AUTH_", "DEV_AUTH_"))
            and key not in {"TEST_DATABASE_URL", "DATABASE_URL", "CURSOR_SIGNING_KEY"}
        }
        return subprocess.run(
            [
                "node",
                "frontend/node_modules/@playwright/test/cli.js",
                "test",
                "-c",
                "tests/e2e/playwright.config.mjs",
                *sys.argv[1:],
            ],
            env=env | accounts,
            check=False,
        ).returncode


if __name__ == "__main__":
    sys.exit(main())
