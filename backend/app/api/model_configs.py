"""HTTP routes for model configuration metadata and administrative actions."""

from collections.abc import Awaitable, Callable
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Query, Request, Response
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from sqlalchemy.exc import InterfaceError, OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeout
from sqlalchemy.orm import Session

from backend.app.api.errors import ErrorInfo, ErrorResponse
from backend.app.api.security import get_app_settings
from backend.app.api.workspace import AdminWorkspace, ScopedWorkspace
from backend.app.core.request_context import get_request_id
from backend.app.core.settings import Settings
from backend.app.db.session import get_db_session
from backend.app.domain import model_configs as service
from backend.app.schemas.datasets import EmptyBody
from backend.app.schemas.model_configs import (
    ModelConfigCreate,
    ModelConfigPage,
    ModelConfigSummary,
    ModelKind,
)

_ERRORS = {
    "INVALID_CURSOR": (400, "分页游标无效"),
    "RESOURCE_NOT_FOUND": (404, "资源不存在"),
    "VALIDATION_ERROR": (422, "请求校验失败"),
    "ENDPOINT_NOT_ALLOWED": (422, "未批准的端点引用"),
    "SERVICE_NOT_READY": (503, "服务尚未就绪"),
}


def _failure(code: str) -> JSONResponse:
    status, message = _ERRORS[code]
    request_id = get_request_id()
    assert request_id is not None
    envelope = ErrorResponse(
        error=ErrorInfo(code=code, message=message, request_id=request_id, details=[])
    )
    return JSONResponse(status_code=status, content=envelope.model_dump())


class ModelConfigRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Awaitable[Response]]:
        handle = super().get_route_handler()

        async def with_model_config_errors(request: Request) -> Response:
            try:
                return await handle(request)
            except service.ModelConfigError as error:
                return _failure(error.code)
            except (OperationalError, InterfaceError, PoolTimeout):
                return _failure("SERVICE_NOT_READY")

        return with_model_config_errors


model_config_router = APIRouter(
    prefix="/model-configs",
    tags=["model-configs"],
    route_class=ModelConfigRoute,
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)

Database = Annotated[Session, Depends(get_db_session)]
AppSettings = Annotated[Settings, Depends(get_app_settings)]
Limit = Annotated[int, Query(ge=1, le=200)]


async def _empty_action_body(
    request: Request, body: Annotated[EmptyBody, Body()] = EmptyBody()
) -> None:
    if await request.body() and await request.json() is None:
        raise service.ModelConfigError("VALIDATION_ERROR")


@model_config_router.get("", responses={400: {"model": ErrorResponse}})
def list_model_configs(
    scope: ScopedWorkspace,
    settings: AppSettings,
    session: Database,
    kind: ModelKind | None = None,
    enabled: bool | None = None,
    limit: Limit = 50,
    cursor: str | None = None,
) -> ModelConfigPage:
    return service.list_model_configs(
        session,
        workspace_id=scope.workspace_id,
        actor_id=scope.principal.subject_id,
        signing_key=settings.cursor_signing_key.get_secret_value(),
        kind=kind,
        enabled=enabled,
        limit=limit,
        cursor=cursor,
    )


@model_config_router.post(
    "",
    status_code=201,
    responses={403: {"model": ErrorResponse}},
)
def create_model_config(
    payload: ModelConfigCreate, session: Database, scope: AdminWorkspace
) -> ModelConfigSummary:
    request_id = get_request_id()
    assert request_id is not None
    return service.create_model_config(
        session,
        payload,
        workspace_id=scope.workspace_id,
        actor_id=scope.principal.subject_id,
        actor_kind=scope.principal.actor_kind,
        request_id=request_id,
    )


@model_config_router.post(
    "/{config_id}:disable",
    dependencies=[Depends(_empty_action_body)],
    responses={403: {"model": ErrorResponse}},
)
def disable_model_config(
    config_id: UUID, session: Database, scope: AdminWorkspace
) -> ModelConfigSummary:
    request_id = get_request_id()
    assert request_id is not None
    return service.disable_model_config(
        session,
        config_id,
        workspace_id=scope.workspace_id,
        actor_id=scope.principal.subject_id,
        actor_kind=scope.principal.actor_kind,
        request_id=request_id,
    )
