"""Auth protocol and schema checks without a database connection."""

from collections.abc import Iterator
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from backend.app.core.settings import Settings
from backend.app.main import create_app

_ORIGIN = "https://eval.example"
_LOGIN = "/api/v1/auth/login"
_PAYLOAD = {"login_name": "test-user", "password": "fixture-password-not-a-real-secret"}


@pytest.fixture
def client() -> Iterator[TestClient]:
    settings = Settings(
        app_env="test",
        database_url="postgresql+psycopg://app@127.0.0.1:1/auth_contract",
        cursor_signing_key="cursor-signing-fixture",
        auth_allowed_origins=(_ORIGIN,),
        auth_rate_limit_key="only-used-for-auth-contract-test-data",
    )
    with TestClient(create_app(settings=settings, enable_database_readiness=True)) as http:
        yield http


@pytest.mark.parametrize(
    "headers",
    [
        [],
        [("Referer", _ORIGIN)],
        [("Origin", _ORIGIN + ".invalid")],
        [("Origin", "http://eval.example")],
        [("Origin", "null")],
        [("Origin", _ORIGIN), ("Origin", _ORIGIN)],
    ],
)
def test_login_requires_exact_single_origin(client: TestClient, headers: list) -> None:
    response = client.post(_LOGIN, json=_PAYLOAD, headers=headers)
    assert response.status_code == 403
    error = response.json()["error"]
    assert error["code"] == "CSRF_INVALID"
    assert error["request_id"] == response.headers["X-Request-ID"]
    assert response.headers["Cache-Control"] == "no-store"
    assert _PAYLOAD["password"] not in response.text


def test_login_requires_json_and_masks_validation_input(client: TestClient) -> None:
    response = client.post(_LOGIN, data=_PAYLOAD, headers={"Origin": _ORIGIN})
    assert response.status_code == 415
    response = client.post(
        _LOGIN,
        json=_PAYLOAD | {"password": "", "EXTRA_CREDENTIAL": "private"},
        headers={"Origin": _ORIGIN},
    )
    assert response.status_code == 422
    assert "EXTRA_CREDENTIAL" not in response.text
    assert "private" not in response.text


@pytest.mark.parametrize("path", ["/auth/session", "/workspaces", "/workspace-members"])
def test_formal_endpoints_reject_duplicate_or_mixed_authorization(
    client: TestClient, path: str
) -> None:
    headers = [("Authorization", "Bearer sample"), ("Authorization", "Bearer other")]
    if path == "/workspace-members":
        headers.append(("X-Workspace-ID", str(UUID(int=1))))
    for supplied in (headers, headers[:1] + headers[2:] + [("Cookie", "eval_session=sample")]):
        response = client.get("/api/v1" + path, headers=supplied)
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "INVALID_TOKEN"
        assert "sample" not in response.text


def test_openapi_formal_auth_and_member_security(client: TestClient) -> None:
    schema = client.get("/openapi.json").json()
    assert schema["components"]["securitySchemes"]["SessionCookie"] == {
        "type": "apiKey",
        "in": "cookie",
        "name": "eval_session",
    }
    paths = schema["paths"]
    assert paths["/api/v1/auth/login"]["post"]["responses"]["429"]["headers"]["Retry-After"]
    assert paths["/api/v1/workspaces"]["get"]["security"] == [{"SessionCookie": []}]
    operation = paths["/api/v1/workspace-members/{user_id}"]["put"]
    assert operation["security"] == [{"SessionCookie": []}]
    assert any(p["name"] == "X-Workspace-ID" and p["required"] for p in operation["parameters"])
    assert "409" in operation["responses"]


def test_security_rejection_logs_only_safe_code(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    response = client.post(
        _LOGIN,
        json=_PAYLOAD,
        headers={"Origin": "https://untrusted.invalid", "X-Workspace-ID": str(UUID(int=23))},
    )
    assert response.status_code == 403
    assert [record.getMessage() for record in caplog.records if record.name == "backend.app.api.errors"] == [
        "Authentication request rejected (CSRF_INVALID)"
    ]


def test_production_login_fails_closed_without_database() -> None:
    settings = Settings(
        app_env="production",
        database_url="postgresql+psycopg://app@127.0.0.1:1/auth_unavailable",
        cursor_signing_key="cursor-signing-fixture",
        auth_allowed_origins=(_ORIGIN,),
        auth_rate_limit_key="only-used-for-auth-contract-test-data",
    )
    with TestClient(create_app(settings=settings, enable_database_readiness=True)) as client:
        response = client.post(_LOGIN, json=_PAYLOAD, headers={"Origin": _ORIGIN})
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "SERVICE_NOT_READY"
        assert not response.headers.get_list("Set-Cookie")
        assert "auth_unavailable" not in response.text
