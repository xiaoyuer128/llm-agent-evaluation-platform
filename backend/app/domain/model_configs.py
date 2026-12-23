"""Versioned model configuration use cases and the M1 invocation entry point."""

import base64
import hmac
import json
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy.orm import Session

from backend.app.adapters.base import (
    ModelConfigurationError,
    ModelRequest,
    ModelResponse,
    ModelValue,
)
from backend.app.adapters.fake import FakeProvider
from backend.app.db import model_configs as repository
from backend.app.db.audit import ActorKind, append_audit_event
from backend.app.db.models import ModelConfig
from backend.app.schemas.model_configs import (
    FakeParameters,
    ModelConfigCreate,
    ModelConfigPage,
    ModelConfigSummary,
    ModelKind,
)

type ErrorCode = Literal[
    "INVALID_CURSOR", "RESOURCE_NOT_FOUND", "VALIDATION_ERROR", "ENDPOINT_NOT_ALLOWED"
]
type CursorPosition = tuple[datetime, UUID]

_FAKE = FakeProvider()


class ModelConfigError(Exception):
    def __init__(self, code: ErrorCode) -> None:
        super().__init__(code)
        self.code = code


def _cursor_signature(signing_key: str, binding: bytes, payload: bytes) -> bytes:
    return hmac.digest(signing_key.encode("utf-8"), binding + b"\0" + payload, "sha256")


def _encode_cursor(signing_key: str, binding: bytes, config: ModelConfig) -> str:
    payload = json.dumps([1, config.created_at.isoformat(), str(config.id)]).encode("ascii")
    signature = _cursor_signature(signing_key, binding, payload)
    return base64.urlsafe_b64encode(payload + signature).decode("ascii").rstrip("=")


def _decode_cursor(signing_key: str, binding: bytes, cursor: str) -> CursorPosition:
    try:
        if not cursor or len(cursor) > 512:
            raise ValueError
        raw = base64.b64decode(cursor + "=" * (-len(cursor) % 4), altchars=b"-_", validate=True)
        payload, signature = raw[:-32], raw[-32:]
        if base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=") != cursor:
            raise ValueError
        if not hmac.compare_digest(signature, _cursor_signature(signing_key, binding, payload)):
            raise ValueError
        version, timestamp, identifier = json.loads(payload)
        created_at = datetime.fromisoformat(timestamp)
        if version != 1 or created_at.tzinfo is None:
            raise ValueError
        return created_at, UUID(identifier)
    except (ValueError, TypeError, AttributeError):
        raise ModelConfigError("INVALID_CURSOR") from None


def list_model_configs(
    session: Session,
    *,
    workspace_id: UUID,
    actor_id: UUID,
    signing_key: str,
    kind: ModelKind | None,
    enabled: bool | None,
    limit: int,
    cursor: str | None,
) -> ModelConfigPage:
    binding = json.dumps(
        ["model-configs", str(actor_id), str(workspace_id), kind, enabled, "created_at:id:desc"]
    ).encode("ascii")
    position = None if cursor is None else _decode_cursor(signing_key, binding, cursor)
    with session.begin():
        configs = repository.list_model_configs(
            session,
            workspace_id=workspace_id,
            kind=kind,
            enabled=enabled,
            before=position,
            limit=limit + 1,
        )
        items = configs[:limit]
        next_cursor = (
            _encode_cursor(signing_key, binding, items[-1]) if len(configs) > limit else None
        )
        return ModelConfigPage(
            items=[ModelConfigSummary.model_validate(config) for config in items],
            next_cursor=next_cursor,
        )


def create_model_config(
    session: Session,
    payload: ModelConfigCreate,
    *,
    workspace_id: UUID,
    actor_id: UUID,
    actor_kind: ActorKind,
    request_id: str,
) -> ModelConfigSummary:
    if payload.provider_endpoint_ref != "fake":
        raise ModelConfigError("ENDPOINT_NOT_ALLOWED")
    if not _FAKE.supports(payload.model_name):
        raise ModelConfigError("VALIDATION_ERROR")

    with session.begin():
        config = repository.add_revision(session, workspace_id=workspace_id, **payload.model_dump())
        append_audit_event(
            session,
            workspace_id=workspace_id,
            actor_id=actor_id,
            actor_kind=actor_kind,
            action="model_config.created",
            resource_type="model_config",
            resource_id=config.id,
            request_id=request_id,
            metadata={"revision": config.revision},
        )
        return ModelConfigSummary.model_validate(config)


def disable_model_config(
    session: Session,
    config_id: UUID,
    *,
    workspace_id: UUID,
    actor_id: UUID,
    actor_kind: ActorKind,
    request_id: str,
) -> ModelConfigSummary:
    with session.begin():
        config = repository.get_for_update(session, workspace_id, config_id)
        if config is None:
            raise ModelConfigError("RESOURCE_NOT_FOUND")
        if config.disabled_at is None:
            config.disabled_at = datetime.now(UTC)
            append_audit_event(
                session,
                workspace_id=workspace_id,
                actor_id=actor_id,
                actor_kind=actor_kind,
                action="model_config.disabled",
                resource_type="model_config",
                resource_id=config.id,
                request_id=request_id,
                metadata={"revision": config.revision, "enabled": False},
            )
        return ModelConfigSummary.model_validate(config)


def invoke_model(
    config: ModelConfig,
    input_value: ModelValue,
    *,
    workspace_id: UUID,
    request_id: str | None = None,
) -> ModelResponse:
    """Invoke a resolved Fake revision outside the caller's database transaction."""
    if config.workspace_id != workspace_id:
        raise ModelConfigError("RESOURCE_NOT_FOUND")
    if (config.kind, config.adapter_key, config.provider, config.provider_endpoint_ref) != (
        "llm",
        "fake",
        "fake",
        "fake",
    ) or config.credential_ref is not None:
        raise ModelConfigurationError
    try:
        FakeParameters.model_validate(config.parameters)
    except ValidationError:
        raise ModelConfigurationError from None
    return _FAKE.invoke(
        ModelRequest(model_name=config.model_name, input=input_value, request_id=request_id)
    )
