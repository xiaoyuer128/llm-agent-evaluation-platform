"""Dataset API routes and their local public error contract."""

from collections.abc import Awaitable, Callable
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel
from sqlalchemy.exc import InterfaceError, OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeout
from sqlalchemy.orm import Session

from backend.app.api.errors import ErrorResponse
from backend.app.api.security import (
    Role,
    get_app_settings,
    require_operator,
    require_viewer,
)
from backend.app.api.workspace import ScopedWorkspace
from backend.app.core.request_context import get_request_id
from backend.app.core.settings import Settings
from backend.app.db.session import get_db_session
from backend.app.domain import datasets as service
from backend.app.schemas.datasets import (
    DatasetCreate,
    DatasetKind,
    DatasetSummary,
    EmptyBody,
    ImportIssue,
    ImportSummary,
    Page,
    VersionSummary,
)

_ERRORS = {
    "INVALID_CURSOR": (400, "分页游标无效"),
    "RESOURCE_NOT_FOUND": (404, "资源不存在"),
    "DATASET_NAME_CONFLICT": (409, "数据集名称已存在"),
    "DATASET_ARCHIVED": (409, "数据集已归档"),
    "VERSION_IMMUTABLE": (409, "已发布版本不可修改"),
    "PAYLOAD_TOO_LARGE": (413, "导入超过大小或行数限制"),
    "UNSUPPORTED_MEDIA_TYPE": (415, "请提交 application/x-ndjson"),
    "DATASET_IMPORT_INVALID": (422, "导入校验失败"),
    "DATASET_VERSION_EMPTY": (422, "空版本不可发布"),
    "VALIDATION_ERROR": (422, "请求校验失败"),
    "SERVICE_NOT_READY": (503, "服务尚未就绪"),
}


class DatasetErrorInfo(BaseModel):
    code: str
    message: str
    request_id: str
    details: list[ImportIssue]


class DatasetErrorResponse(BaseModel):
    error: DatasetErrorInfo


def _failure(error: service.DatasetError) -> JSONResponse:
    status, message = _ERRORS[error.code]
    request_id = get_request_id()
    assert request_id is not None
    envelope = DatasetErrorResponse(
        error=DatasetErrorInfo(
            code=error.code,
            message=message,
            request_id=request_id,
            details=error.issues,
        )
    )
    return JSONResponse(status_code=status, content=envelope.model_dump())


class DatasetRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Awaitable[Response]]:
        handle = super().get_route_handler()

        async def with_dataset_errors(request: Request) -> Response:
            try:
                return await handle(request)
            except service.DatasetError as error:
                return _failure(error)
            except (OperationalError, InterfaceError, PoolTimeout):
                return _failure(service.DatasetError("SERVICE_NOT_READY"))

        return with_dataset_errors


_COMMON_RESPONSES = {
    401: {"model": ErrorResponse},
    403: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
    503: {"model": DatasetErrorResponse},
}
_CONFLICT_RESPONSE = {409: {"model": DatasetErrorResponse}}
_CURSOR_RESPONSE = {400: {"model": DatasetErrorResponse}}
_UNPROCESSABLE_RESPONSE = {
    422: {"description": "请求或数据集校验失败", "model": ErrorResponse | DatasetErrorResponse}
}

dataset_router = APIRouter(
    prefix="/datasets",
    tags=["datasets"],
    route_class=DatasetRoute,
    responses=_COMMON_RESPONSES,
)

Database = Annotated[Session, Depends(get_db_session)]
AppSettings = Annotated[Settings, Depends(get_app_settings)]
Limit = Annotated[int, Query(ge=1, le=200)]


async def empty_action_body(
    request: Request, body: Annotated[EmptyBody, Body()] = EmptyBody()
) -> None:
    if (await request.body()).strip() == b"null":
        raise service.DatasetError("VALIDATION_ERROR")


@dataset_router.post("", status_code=201, responses=_CONFLICT_RESPONSE)
def create_dataset(
    payload: DatasetCreate,
    session: Database,
    scope: ScopedWorkspace,
    _role: Annotated[Role, Depends(require_operator)],
) -> DatasetSummary:
    return service.create_dataset(
        session, payload, workspace_id=scope.workspace_id, actor_id=scope.principal.subject_id
    )


@dataset_router.get("", responses=_CURSOR_RESPONSE)
def list_datasets(
    session: Database,
    scope: ScopedWorkspace,
    settings: AppSettings,
    _role: Annotated[Role, Depends(require_viewer)],
    kind: DatasetKind | None = None,
    archived: bool | None = None,
    limit: Limit = 50,
    cursor: str | None = None,
) -> Page[DatasetSummary]:
    return service.list_datasets(
        session,
        workspace_id=scope.workspace_id,
        actor_id=scope.principal.subject_id,
        signing_key=settings.cursor_signing_key.get_secret_value(),
        kind=kind,
        archived=archived,
        limit=limit,
        cursor=cursor,
    )


@dataset_router.get("/{dataset_id}/versions", responses=_CURSOR_RESPONSE)
def list_versions(
    dataset_id: UUID,
    session: Database,
    scope: ScopedWorkspace,
    settings: AppSettings,
    _role: Annotated[Role, Depends(require_viewer)],
    limit: Limit = 50,
    cursor: str | None = None,
) -> Page[VersionSummary]:
    return service.list_versions(
        session,
        dataset_id,
        workspace_id=scope.workspace_id,
        actor_id=scope.principal.subject_id,
        signing_key=settings.cursor_signing_key.get_secret_value(),
        limit=limit,
        cursor=cursor,
    )


@dataset_router.post(
    "/{dataset_id}/versions",
    status_code=201,
    dependencies=[Depends(empty_action_body)],
    responses=_CONFLICT_RESPONSE,
)
def create_version(
    dataset_id: UUID,
    session: Database,
    scope: ScopedWorkspace,
    _role: Annotated[Role, Depends(require_operator)],
) -> VersionSummary:
    return service.create_version(session, dataset_id, workspace_id=scope.workspace_id)


_JSONL_EXAMPLES = {
    "llm": {
        "value": '{"case_key":"faq-001","input":{"question":"订单取消后可以恢复吗？"},'
        '"expectation":{"accepted_answers":["不能恢复"]},"tags":["faq","zh"]}\n'
    },
    "agent": {
        "value": '{"case_key":"agent-001","input":{"task":"查询订单","fixture_key":"orders"},'
        '"expectation":{"completion_assertions":[],"allowed_tool_paths":[]}}\n'
    },
}


@dataset_router.post(
    "/{dataset_id}/versions/{version_id}/items:import",
    responses=_CONFLICT_RESPONSE
    | _UNPROCESSABLE_RESPONSE
    | {
        413: {"model": DatasetErrorResponse},
        415: {"model": DatasetErrorResponse},
    },
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/x-ndjson": {"schema": {"type": "string"}, "examples": _JSONL_EXAMPLES},
            },
        }
    },
)
async def import_items(
    dataset_id: UUID,
    version_id: UUID,
    request: Request,
    session: Database,
    scope: ScopedWorkspace,
    _role: Annotated[Role, Depends(require_operator)],
    dry_run: Annotated[bool, Query()] = False,
) -> ImportSummary:
    media_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if media_type != "application/x-ndjson":
        raise service.DatasetError("UNSUPPORTED_MEDIA_TYPE")
    lines = await service.read_jsonl(request.stream())
    return await run_in_threadpool(
        service.import_version,
        session,
        dataset_id,
        version_id,
        lines,
        workspace_id=scope.workspace_id,
        dry_run=dry_run,
    )


@dataset_router.post(
    "/{dataset_id}/versions/{version_id}:publish",
    dependencies=[Depends(empty_action_body)],
    responses=_CONFLICT_RESPONSE | _UNPROCESSABLE_RESPONSE,
)
def publish_version(
    dataset_id: UUID,
    version_id: UUID,
    session: Database,
    scope: ScopedWorkspace,
    _role: Annotated[Role, Depends(require_operator)],
) -> VersionSummary:
    request_id = get_request_id()
    assert request_id is not None
    return service.publish_version(
        session,
        dataset_id,
        version_id,
        workspace_id=scope.workspace_id,
        actor_id=scope.principal.subject_id,
        request_id=request_id,
    )


@dataset_router.post(
    "/{dataset_id}:archive",
    dependencies=[Depends(empty_action_body)],
)
def archive_dataset(
    dataset_id: UUID,
    session: Database,
    scope: ScopedWorkspace,
    _role: Annotated[Role, Depends(require_operator)],
) -> DatasetSummary:
    return service.archive_dataset(session, dataset_id, workspace_id=scope.workspace_id)
