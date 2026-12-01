"""Synchronous PostgreSQL queries for versioned model configurations."""

from collections.abc import Sequence
from datetime import datetime
from hashlib import sha256
from uuid import UUID

from sqlalchemy import func, select, tuple_
from sqlalchemy.orm import Session

from backend.app.db.models import ModelConfig


def list_model_configs(
    session: Session,
    *,
    workspace_id: UUID,
    kind: str | None,
    enabled: bool | None,
    before: tuple[datetime, UUID] | None,
    limit: int,
) -> Sequence[ModelConfig]:
    query = select(ModelConfig).where(ModelConfig.workspace_id == workspace_id)
    if kind is not None:
        query = query.where(ModelConfig.kind == kind)
    if enabled is not None:
        query = query.where(
            ModelConfig.disabled_at.is_(None) if enabled else ModelConfig.disabled_at.is_not(None)
        )
    if before is not None:
        query = query.where(tuple_(ModelConfig.created_at, ModelConfig.id) < tuple_(*before))
    return session.scalars(
        query.order_by(ModelConfig.created_at.desc(), ModelConfig.id.desc()).limit(limit)
    ).all()


def add_revision(
    session: Session,
    *,
    workspace_id: UUID,
    config_key: str,
    kind: str,
    adapter_key: str,
    provider: str,
    model_name: str,
    provider_endpoint_ref: str,
    parameters: dict[str, object],
) -> ModelConfig:
    # An advisory transaction lock also serializes creators of a previously unseen key.
    digest = sha256(
        b"model_configs.revision\0" + workspace_id.bytes + config_key.encode("ascii")
    ).digest()
    lock_id = int.from_bytes(digest[:8], byteorder="big", signed=True)
    session.execute(select(func.pg_advisory_xact_lock(lock_id)))
    latest = session.scalar(
        select(func.max(ModelConfig.revision)).where(
            ModelConfig.workspace_id == workspace_id, ModelConfig.config_key == config_key
        )
    )
    config = ModelConfig(
        workspace_id=workspace_id,
        config_key=config_key,
        revision=(latest or 0) + 1,
        kind=kind,
        adapter_key=adapter_key,
        provider=provider,
        model_name=model_name,
        provider_endpoint_ref=provider_endpoint_ref,
        credential_ref=None,
        parameters=parameters,
    )
    session.add(config)
    session.flush()
    return config


def get_for_update(session: Session, workspace_id: UUID, config_id: UUID) -> ModelConfig | None:
    statement = (
        select(ModelConfig)
        .where(ModelConfig.workspace_id == workspace_id, ModelConfig.id == config_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    return session.scalar(statement)
