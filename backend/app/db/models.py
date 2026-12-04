"""Workspace ownership and the five core relations."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.db.base import Base


class Workspace(Base):
    __tablename__ = "workspaces"

    id: Mapped[UUID] = mapped_column(
        Uuid, primary_key=True, server_default=text("gen_random_uuid()")
    )
    slug: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )


class WorkspaceScoped:
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="RESTRICT"))


class Dataset(WorkspaceScoped, Base):
    __tablename__ = "datasets"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_datasets_workspace_id_id"),
        UniqueConstraint("workspace_id", "name", name="uq_datasets_workspace_id_name"),
        Index(
            "ix_datasets_workspace_created_at",
            "workspace_id",
            text("created_at DESC"),
            text("id DESC"),
        ),
        CheckConstraint("char_length(btrim(name)) > 0", name="name_nonblank"),
        CheckConstraint("kind IN ('llm', 'agent')", name="kind"),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid, primary_key=True, server_default=text("gen_random_uuid()")
    )
    name: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(5))
    description: Mapped[str] = mapped_column(Text)
    created_by: Mapped[UUID] = mapped_column(Uuid)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class DatasetVersion(WorkspaceScoped, Base):
    __tablename__ = "dataset_versions"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_dataset_versions_workspace_id_id"),
        UniqueConstraint(
            "workspace_id",
            "dataset_id",
            "version_no",
            name="uq_dataset_versions_workspace_dataset_version",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "dataset_id"],
            ["datasets.workspace_id", "datasets.id"],
            name="fk_dataset_versions_workspace_datasets",
            ondelete="RESTRICT",
        ),
        CheckConstraint("version_no > 0", name="version_no_positive"),
        CheckConstraint("item_count >= 0", name="item_count_nonnegative"),
        CheckConstraint("status IN ('draft', 'published')", name="status"),
        CheckConstraint("checksum ~ '^[0-9a-f]{64}$'", name="checksum_sha256"),
        CheckConstraint(
            "(status <> 'draft' OR (published_at IS NULL AND checksum IS NULL)) AND "
            "(status <> 'published' OR (published_at IS NOT NULL AND checksum IS NOT NULL "
            "AND item_count > 0))",
            name="publication",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid, primary_key=True, server_default=text("gen_random_uuid()")
    )
    dataset_id: Mapped[UUID] = mapped_column(Uuid)
    version_no: Mapped[int]
    status: Mapped[str] = mapped_column(String(9), server_default="draft")
    checksum: Mapped[str | None] = mapped_column(String(64))
    item_count: Mapped[int] = mapped_column(server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class DatasetItem(WorkspaceScoped, Base):
    __tablename__ = "dataset_items"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_dataset_items_workspace_id_id"),
        UniqueConstraint(
            "workspace_id",
            "dataset_version_id",
            "case_key",
            name="uq_dataset_items_workspace_version_case_key",
        ),
        UniqueConstraint(
            "workspace_id",
            "dataset_version_id",
            "ordinal",
            name="uq_dataset_items_workspace_version_ordinal",
        ),
        UniqueConstraint("id", "dataset_version_id", name="uq_dataset_items_id_dataset_version_id"),
        ForeignKeyConstraint(
            ["workspace_id", "dataset_version_id"],
            ["dataset_versions.workspace_id", "dataset_versions.id"],
            name="fk_dataset_items_workspace_dataset_versions",
            ondelete="RESTRICT",
        ),
        CheckConstraint("char_length(btrim(case_key)) > 0", name="case_key_nonblank"),
        CheckConstraint("ordinal >= 0", name="ordinal_nonnegative"),
        CheckConstraint("jsonb_typeof(input) = 'object'", name="input_object"),
        CheckConstraint("jsonb_typeof(expectation) = 'object'", name="expectation_object"),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid, primary_key=True, server_default=text("gen_random_uuid()")
    )
    dataset_version_id: Mapped[UUID] = mapped_column(Uuid)
    case_key: Mapped[str] = mapped_column(String(128))
    ordinal: Mapped[int]
    input: Mapped[dict[str, Any]] = mapped_column(JSONB(none_as_null=True))
    expectation: Mapped[dict[str, Any]] = mapped_column(JSONB(none_as_null=True))
    tags: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default=text("'{}'::text[]"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )


class ModelConfig(WorkspaceScoped, Base):
    __tablename__ = "model_configs"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_model_configs_workspace_id_id"),
        UniqueConstraint(
            "workspace_id",
            "config_key",
            "revision",
            name="uq_model_configs_workspace_id_config_key_revision",
        ),
        Index(
            "ix_model_configs_workspace_created_at",
            "workspace_id",
            text("created_at DESC"),
            text("id DESC"),
        ),
        CheckConstraint("char_length(btrim(config_key)) > 0", name="config_key_nonblank"),
        CheckConstraint("revision > 0", name="revision_positive"),
        CheckConstraint("kind IN ('llm', 'agent')", name="kind"),
        CheckConstraint("char_length(btrim(adapter_key)) > 0", name="adapter_key_nonblank"),
        CheckConstraint("char_length(btrim(provider)) > 0", name="provider_nonblank"),
        CheckConstraint("char_length(btrim(model_name)) > 0", name="model_name_nonblank"),
        CheckConstraint(
            "char_length(btrim(provider_endpoint_ref)) > 0", name="provider_endpoint_ref_nonblank"
        ),
        CheckConstraint("jsonb_typeof(parameters) = 'object'", name="parameters_object"),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid, primary_key=True, server_default=text("gen_random_uuid()")
    )
    config_key: Mapped[str] = mapped_column(String(64))
    revision: Mapped[int]
    kind: Mapped[str] = mapped_column(String(5))
    adapter_key: Mapped[str] = mapped_column(String(128))
    provider: Mapped[str] = mapped_column(String(128))
    model_name: Mapped[str] = mapped_column(String(128))
    provider_endpoint_ref: Mapped[str] = mapped_column(String(128))
    # This column is for a server-side reference. Secret values remain outside the schema.
    credential_ref: Mapped[str | None] = mapped_column(Text)
    parameters: Mapped[dict[str, Any]] = mapped_column(
        JSONB(none_as_null=True), server_default=text("'{}'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )
    disabled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AuditEvent(WorkspaceScoped, Base):
    __tablename__ = "audit_events"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_audit_events_workspace_id_id"),
        CheckConstraint("actor_kind IN ('legacy', 'user', 'dev_bearer')", name="actor_kind"),
        CheckConstraint("char_length(btrim(action)) > 0", name="action_nonblank"),
        CheckConstraint("char_length(btrim(resource_type)) > 0", name="resource_type_nonblank"),
        CheckConstraint("char_length(btrim(request_id)) > 0", name="request_id_nonblank"),
        CheckConstraint("jsonb_typeof(metadata) = 'object'", name="metadata_object"),
        Index(
            "ix_audit_events_workspace_resource_created_at",
            "workspace_id",
            "resource_type",
            "resource_id",
            "created_at",
            "id",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid, primary_key=True, server_default=text("gen_random_uuid()")
    )
    actor_id: Mapped[UUID] = mapped_column(Uuid)
    actor_kind: Mapped[str] = mapped_column(String(10))
    action: Mapped[str] = mapped_column(String(128))
    resource_type: Mapped[str] = mapped_column(String(128))
    resource_id: Mapped[UUID] = mapped_column(Uuid)
    request_id: Mapped[str] = mapped_column(String(128))
    event_metadata: Mapped[dict[str, Any]] = mapped_column(
        "metadata", JSONB(none_as_null=True), server_default=text("'{}'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "login_name <> '' AND login_name = lower(btrim(login_name))",
            name="login_name_normalized",
        ),
        CheckConstraint("password_hash LIKE '$argon2id$%'", name="argon2id"),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid, primary_key=True, server_default=text("gen_random_uuid()")
    )
    login_name: Mapped[str] = mapped_column(String(64), unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    disabled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )


class UserSession(Base):
    __tablename__ = "user_sessions"
    __table_args__ = (
        CheckConstraint(
            "octet_length(token_digest) = 32 AND octet_length(csrf_digest) = 32",
            name="digest_length",
        ),
        CheckConstraint("expires_at > created_at", name="expiration"),
        Index("ix_user_sessions_user_expiry", "user_id", "expires_at"),
        Index("ix_user_sessions_expires_at", "expires_at"),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid, primary_key=True, server_default=text("gen_random_uuid()")
    )
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    token_digest: Mapped[bytes] = mapped_column(LargeBinary, unique=True)
    csrf_digest: Mapped[bytes] = mapped_column(LargeBinary)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )


class AuthLoginBucket(Base):
    __tablename__ = "auth_login_buckets"
    __table_args__ = (
        CheckConstraint("scope IN ('origin', 'login')", name="scope"),
        CheckConstraint("octet_length(key_digest) = 32", name="digest_length"),
        CheckConstraint(
            "(scope = 'origin' AND attempt_count BETWEEN 1 AND 30) OR "
            "(scope = 'login' AND attempt_count BETWEEN 1 AND 5)",
            name="attempt_count",
        ),
        CheckConstraint(
            "expires_at = window_started_at + interval '15 minutes'", name="expiration"
        ),
        Index("ix_auth_login_buckets_expires_at", "expires_at"),
    )

    scope: Mapped[str] = mapped_column(String(6), primary_key=True)
    key_digest: Mapped[bytes] = mapped_column(LargeBinary, primary_key=True)
    window_started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    attempt_count: Mapped[int]
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class WorkspaceMember(Base):
    __tablename__ = "workspace_members"
    __table_args__ = (
        CheckConstraint("role IN ('viewer', 'operator', 'admin')", name="role"),
        Index("ix_workspace_members_user_workspace", "user_id", "workspace_id"),
        Index(
            "ix_workspace_members_workspace_created_user",
            "workspace_id",
            text("created_at DESC"),
            text("user_id DESC"),
        ),
        Index(
            "ix_workspace_members_workspace_role_created_user",
            "workspace_id",
            "role",
            text("created_at DESC"),
            text("user_id DESC"),
        ),
    )

    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="RESTRICT"), primary_key=True
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True
    )
    role: Mapped[str] = mapped_column(String(8))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )


class LegacyActorMapping(Base):
    __tablename__ = "legacy_actor_mappings"
    __table_args__ = (CheckConstraint("source = 'pre_authentication'", name="source"),)

    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="RESTRICT"), primary_key=True
    )
    original_actor_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    source: Mapped[str] = mapped_column(String(32))
    migration_revision: Mapped[str] = mapped_column(String(32))
    mapped_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )
