"""Formal Cookie sessions and the explicit local/test Bearer compatibility path."""

import hmac
from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request
from fastapi.security import APIKeyCookie, HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.exc import InterfaceError, OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeout
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException

from backend.app.api.errors import AuthHTTPError, InvalidTokenError
from backend.app.core.auth import CSRF_COOKIE, SESSION_COOKIE, valid_csrf
from backend.app.core.auth import Role as Role
from backend.app.core.settings import Settings
from backend.app.db.audit import ActorKind
from backend.app.db.session import get_db_session
from backend.app.domain.auth import AuthError, SessionIdentity, identify_session

bearer_scheme = HTTPBearer(scheme_name="BearerAuth", auto_error=False)
session_scheme = APIKeyCookie(name=SESSION_COOKIE, scheme_name="SessionCookie", auto_error=False)

Database = Annotated[Session, Depends(get_db_session)]
_WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


@dataclass(frozen=True)
class Principal:
    subject_id: UUID
    role: Role
    actor_kind: ActorKind


def get_app_settings(request: Request) -> Settings:
    settings = getattr(request.app.state, "settings", None)
    if settings is None:
        raise HTTPException(status_code=503)
    return settings


AppSettings = Annotated[Settings, Depends(get_app_settings)]


def get_current_role(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    settings: AppSettings,
) -> Role:
    """Authenticate a development credential only."""
    authorization = request.headers.getlist("Authorization")
    if not authorization:
        raise HTTPException(status_code=401)

    token = settings.dev_auth_token
    role = settings.dev_auth_role
    if (
        len(authorization) != 1
        or _cookie_values(request, SESSION_COOKIE)
        or credentials is None
        or settings.app_env not in {"local", "test"}
        or token is None
        or role is None
        or settings.dev_auth_subject_id is None
        or not hmac.compare_digest(
            credentials.credentials.encode("utf-8"),
            token.get_secret_value().encode("utf-8"),
        )
    ):
        raise InvalidTokenError()
    return role


def _cookie_values(request: Request, name: str) -> list[str]:
    values = []
    for header in request.headers.getlist("Cookie"):
        for part in header.split(";"):
            key, separator, value = part.strip().partition("=")
            if separator and key.strip() == name:
                values.append(value.strip())
    return values


def check_origin(request: Request, settings: Settings) -> None:
    origins = request.headers.getlist("Origin")
    if len(origins) != 1 or origins[0] not in settings.auth_allowed_origins:
        raise AuthHTTPError("CSRF_INVALID")


def _session_identity(request: Request, settings: Settings, session: Session) -> SessionIdentity:
    tokens = _cookie_values(request, SESSION_COOKIE)
    if not tokens:
        raise AuthHTTPError("AUTH_REQUIRED")
    if (
        len(tokens) != 1
        or request.headers.getlist("Authorization")
        or not settings.session_auth_enabled
    ):
        raise AuthHTTPError("INVALID_TOKEN")
    if request.method in _WRITE_METHODS:
        check_origin(request, settings)
    try:
        identity = identify_session(session, tokens[0])
    except AuthError:
        raise AuthHTTPError("INVALID_TOKEN") from None
    except (OperationalError, InterfaceError, PoolTimeout):
        raise HTTPException(status_code=503) from None
    if request.method in _WRITE_METHODS:
        cookies, headers = (
            _cookie_values(request, CSRF_COOKIE),
            request.headers.getlist("X-CSRF-Token"),
        )
        if (
            len(cookies) != 1
            or len(headers) != 1
            or not valid_csrf(cookies[0], headers[0], identity.csrf_digest)
        ):
            raise AuthHTTPError("CSRF_INVALID")
    return identity


def require_session(
    request: Request,
    settings: AppSettings,
    session: Database,
    _cookie: Annotated[str | None, Depends(session_scheme)],
) -> SessionIdentity:
    if request.headers.getlist("Authorization"):
        raise AuthHTTPError("INVALID_TOKEN")
    return _session_identity(request, settings, session)


SignedIn = Annotated[SessionIdentity, Depends(require_session)]


def get_request_identity(
    request: Request,
    settings: AppSettings,
    session: Database,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    _cookie: Annotated[str | None, Depends(session_scheme)],
) -> Principal | SessionIdentity:
    if _cookie_values(request, SESSION_COOKIE):
        return _session_identity(request, settings, session)
    role = get_current_role(request, credentials, settings)
    assert settings.dev_auth_subject_id is not None
    return Principal(settings.dev_auth_subject_id, role, "dev_bearer")


def require_viewer(role: Annotated[Role, Depends(get_current_role)]) -> Role:
    return role


def require_operator(role: Annotated[Role, Depends(get_current_role)]) -> Role:
    if role not in {"operator", "admin"}:
        raise HTTPException(status_code=403)
    return role


def require_admin(role: Annotated[Role, Depends(get_current_role)]) -> Role:
    if role != "admin":
        raise HTTPException(status_code=403)
    return role
