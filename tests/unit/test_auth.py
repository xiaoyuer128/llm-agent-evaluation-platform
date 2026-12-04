"""Unit checks for auth primitives, configuration and host CLI input."""

from datetime import timedelta
from hashlib import sha256

import pytest
from argon2 import Type, extract_parameters
from pydantic import SecretStr, ValidationError

from backend.app.core.auth import (
    SESSION_LIFETIME,
    hash_password,
    new_token,
    normalize_login_name,
    token_digest,
    valid_csrf,
    verify_password,
)
from backend.app.core.settings import Settings, SettingsError, get_settings
from backend.app.schemas.auth import LoginRequest
from scripts import accounts

_PASSWORD = "Test only: a lengthy passphrase"
_SETTINGS = {
    "app_env": "test",
    "database_url": "postgresql://app@127.0.0.1/test",
    "cursor_signing_key": "cursor-signing-fixture",
}
_KEY = "auth-test-only-fixture-for-rate-buckets"


def test_password_hash_uses_argon2id_with_unique_salts() -> None:
    first, second = hash_password(_PASSWORD), hash_password(_PASSWORD)
    assert first != second
    params = extract_parameters(first)
    assert (params.type, params.memory_cost, params.time_cost, params.parallelism) == (
        Type.ID,
        19456,
        2,
        1,
    )
    assert verify_password(_PASSWORD, first)
    assert not verify_password("different test password", first)
    assert not verify_password(_PASSWORD, None)
    assert not verify_password(_PASSWORD, "invalid PHC")


@pytest.mark.parametrize("password", ["too short", " " * 15, "x" * 1025])
def test_host_provisioning_rejects_invalid_password_length_or_blank(password: str) -> None:
    with pytest.raises(ValueError):
        hash_password(password)


def test_login_normalizes_name_and_masks_secret() -> None:
    payload = LoginRequest(login_name=" ALIce ", password=_PASSWORD)
    assert payload.login_name == "alice"
    assert isinstance(payload.password, SecretStr)
    assert _PASSWORD not in repr(payload)
    assert _PASSWORD not in payload.model_dump_json()


@pytest.mark.parametrize("value", ["", " a\x00b ", " " * 8, "a" * 65])
def test_invalid_login_names_are_not_normalized_into_bucket_keys(value: str) -> None:
    with pytest.raises(ValueError):
        normalize_login_name(value)


def test_session_and_csrf_use_independent_credentials_and_fixed_lifetime() -> None:
    token, csrf = new_token(), new_token()
    assert len(token) == len(csrf) == 43
    assert token != csrf
    digest = token_digest(csrf)
    assert digest == sha256(csrf.encode()).digest()
    assert token_digest(token) != digest
    assert digest is not None
    assert valid_csrf(csrf, csrf, digest)
    assert not valid_csrf(None, csrf, digest)
    assert not valid_csrf(csrf, token, digest)
    assert not valid_csrf(token, token, digest)
    assert token_digest("nön-ascii") is None
    assert token_digest("a" * 44) is None
    assert SESSION_LIFETIME == timedelta(hours=12)


@pytest.mark.parametrize(
    "origin",
    [
        "https://example.test/",
        "https://example.test?x=y",
        "null",
        "*",
        "https://*.example.test",
        "https://alice@example.test",
        "https://example.test:443",
        "https://example.test:",
        "https://EXAMPLE.test",
    ],
)
def test_origins_require_exact_canonical_origins(origin: str) -> None:
    with pytest.raises(ValidationError, match="AUTH_ALLOWED_ORIGINS"):
        Settings(**_SETTINGS, auth_allowed_origins=(origin,), auth_rate_limit_key=_KEY)


def test_auth_configuration_is_opt_in_and_requires_production_https() -> None:
    assert not Settings(**_SETTINGS).session_auth_enabled
    with pytest.raises(ValidationError, match="configured together"):
        Settings(**_SETTINGS, auth_rate_limit_key=_KEY)
    production = _SETTINGS | {"app_env": "production"}
    with pytest.raises(ValidationError, match="HTTPS"):
        Settings(
            **production, auth_allowed_origins=("http://example.test",), auth_rate_limit_key=_KEY
        )
    settings = Settings(
        **production,
        auth_allowed_origins=("https://[::1]:8443",),
        auth_rate_limit_key=_KEY,
    )
    assert settings.session_auth_enabled
    assert _KEY not in settings.model_dump_json()


def test_invalid_environment_origin_json_is_reported_without_echo(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bad_value = "bad-origin-external-value"
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", _SETTINGS["database_url"])
    monkeypatch.setenv("CURSOR_SIGNING_KEY", _SETTINGS["cursor_signing_key"])
    monkeypatch.setenv("AUTH_ALLOWED_ORIGINS", bad_value)
    get_settings.cache_clear()
    try:
        with pytest.raises(SettingsError, match="AUTH_ALLOWED_ORIGINS") as error:
            get_settings()
        assert bad_value not in str(error.value)
        assert error.value.__context__ is None
    finally:
        get_settings.cache_clear()


def test_cli_refuses_non_interactive_password_input(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(accounts.sys.stdin, "isatty", lambda: False)
    with pytest.raises(ValueError, match="interactive terminal"):
        accounts._password("Password: ")


def test_cli_checks_confirmation(monkeypatch: pytest.MonkeyPatch) -> None:
    answers = iter([_PASSWORD, "different value"])
    monkeypatch.setattr(accounts, "_password", lambda _: next(answers))
    with pytest.raises(ValueError, match="do not match"):
        accounts._new_password()
