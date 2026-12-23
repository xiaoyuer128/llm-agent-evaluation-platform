"""HTTP contract for formal session and workspace administration."""

from collections.abc import Awaitable, Callable
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response
from fastapi.routing import APIRoute
from sqlalchemy.exc import InterfaceError, OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeout
from starlette.exceptions import HTTPException

from backend.app.api.errors import AuthHTTPError, ErrorResponse
from backend.app.api.security import AppSettings, Database, SignedIn, check_origin
from backend.app.api.workspace import MemberAdminWorkspace
from backend.app.core.auth import CSRF_COOKIE, SESSION_COOKIE, SESSION_LIFETIME, Role
from backend.app.core.request_context import get_request_id
from backend.app.core.settings import Settings
from backend.app.domain import accounts
from backend.app.domain import auth as service
from backend.app.schemas.auth import (
    ChangeRole,
    LoginRequest,
    MemberView,
    SessionView,
    WorkspaceView,
)
from backend.app.schemas.datasets import Page


class AuthRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Awaitable[Response]]:
        handle = super().get_route_handler()
        is_login = self.endpoint.__name__ == "login"

        async def with_auth_errors(request: Request) -> Response:
            try:
                if is_login:
                    media_types = request.headers.getlist("Content-Type")
                    if (
                        len(media_types) != 1
                        or media_types[0].split(";", 1)[0].strip().lower() != "application/json"
                    ):
                        raise HTTPException(status_code=415)
                return await handle(request)
            except service.AuthError as error:
                raise AuthHTTPError(error.code, retry_after=error.retry_after) from None
            except (OperationalError, InterfaceError, PoolTimeout):
                raise HTTPException(status_code=503) from None

        return with_auth_errors


def _responses(*statuses: int) -> dict[int, dict]:
    return {status: {"model": ErrorResponse} for status in statuses}


auth_router = APIRouter(
    prefix="/auth",
    tags=["authentication"],
    route_class=AuthRoute,
    responses=_responses(401, 403, 422, 503),
)
workspace_router = APIRouter(
    tags=["workspaces"],
    route_class=AuthRoute,
    responses=_responses(401, 403, 404, 422, 503),
)
Limit = Annotated[int, Query(ge=1, le=200)]


def _secure_cookie(request: Request, settings: Settings) -> bool:
    return request.url.scheme == "https" or settings.app_env in {"staging", "production"}


@auth_router.post(
    "/login",
    responses=_responses(415)
    | {
        429: {
            "model": ErrorResponse,
            "headers": {"Retry-After": {"schema": {"type": "integer", "minimum": 1}}},
        },
    },
)
def login(
    request: Request,
    response: Response,
    payload: LoginRequest,
    settings: AppSettings,
    session: Database,
) -> SessionView:
    if request.headers.getlist("Authorization"):
        raise AuthHTTPError("INVALID_TOKEN")
    if not settings.session_auth_enabled:
        raise HTTPException(status_code=503)
    check_origin(request, settings)
    key = settings.auth_rate_limit_key
    request_id = get_request_id()
    assert key is not None
    assert request_id is not None
    view, session_token, csrf_token = service.login(
        session,
        payload.login_name,
        payload.password.get_secret_value(),
        peer=request.client.host if request.client is not None else None,
        rate_key=key.get_secret_value(),
        request_id=request_id,
    )
    for name, value, http_only in (
        (SESSION_COOKIE, session_token, True),
        (CSRF_COOKIE, csrf_token, False),
    ):
        response.set_cookie(
            name,
            value,
            max_age=int(SESSION_LIFETIME.total_seconds()),
            httponly=http_only,
            secure=_secure_cookie(request, settings),
            samesite="lax",
            path="/",
        )
    return view


@auth_router.get("/session")
def current_session(identity: SignedIn) -> SessionView:
    return identity.public_view()


@auth_router.post("/logout", status_code=204)
def logout(
    request: Request,
    response: Response,
    identity: SignedIn,
    settings: AppSettings,
    session: Database,
) -> None:
    request_id = get_request_id()
    assert request_id is not None
    service.logout(session, identity, request_id=request_id)
    for name in (SESSION_COOKIE, CSRF_COOKIE):
        response.delete_cookie(
            name,
            httponly=name == SESSION_COOKIE,
            secure=_secure_cookie(request, settings),
            samesite="lax",
            path="/",
        )


@workspace_router.get("/workspaces", responses=_responses(400))
def list_workspaces(
    identity: SignedIn,
    settings: AppSettings,
    session: Database,
    limit: Limit = 50,
    cursor: str | None = None,
) -> Page[WorkspaceView]:
    return accounts.list_workspaces(
        session, identity, settings.cursor_signing_key.get_secret_value(), limit, cursor
    )


@workspace_router.get("/workspace-members", responses=_responses(400))
def list_members(
    identity: SignedIn,
    scope: MemberAdminWorkspace,
    settings: AppSettings,
    session: Database,
    role: Role | None = None,
    limit: Limit = 50,
    cursor: str | None = None,
) -> Page[MemberView]:
    return accounts.list_members(
        session,
        identity,
        scope.workspace_id,
        settings.cursor_signing_key.get_secret_value(),
        role=role,
        limit=limit,
        cursor=cursor,
    )


@workspace_router.put("/workspace-members/{user_id}", responses=_responses(409))
def set_member(
    user_id: UUID,
    payload: ChangeRole,
    identity: SignedIn,
    scope: MemberAdminWorkspace,
    session: Database,
) -> MemberView:
    request_id = get_request_id()
    assert request_id is not None
    result = accounts.change_member(
        session, identity, scope.workspace_id, user_id, payload.role, request_id=request_id
    )
    assert result is not None
    return result


@workspace_router.delete("/workspace-members/{user_id}", status_code=204, responses=_responses(409))
def remove_member(
    user_id: UUID,
    identity: SignedIn,
    scope: MemberAdminWorkspace,
    session: Database,
) -> None:
    request_id = get_request_id()
    assert request_id is not None
    accounts.change_member(
        session, identity, scope.workspace_id, user_id, None, request_id=request_id
    )


@workspace_router.post("/accounts/{user_id}:disable", status_code=204, responses=_responses(409))
def disable_account(
    user_id: UUID,
    identity: SignedIn,
    scope: MemberAdminWorkspace,
    session: Database,
) -> None:
    _account_action(session, identity, scope.workspace_id, user_id, "disable")


@workspace_router.post("/accounts/{user_id}:enable", status_code=204)
def enable_account(
    user_id: UUID,
    identity: SignedIn,
    scope: MemberAdminWorkspace,
    session: Database,
) -> None:
    _account_action(session, identity, scope.workspace_id, user_id, "enable")


@workspace_router.delete("/accounts/{user_id}/sessions", status_code=204)
def revoke_account_sessions(
    user_id: UUID,
    identity: SignedIn,
    scope: MemberAdminWorkspace,
    session: Database,
) -> None:
    _account_action(session, identity, scope.workspace_id, user_id, "revoke_sessions")


def _account_action(
    session: Database,
    identity: SignedIn,
    workspace_id: UUID,
    user_id: UUID,
    action: accounts.AccountAction,
) -> None:
    request_id = get_request_id()
    assert request_id is not None
    accounts.administer_account(
        session,
        workspace_id,
        user_id,
        action,
        request_id=request_id,
        session_actor=identity,
    )
