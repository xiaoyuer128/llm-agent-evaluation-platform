"""Backfill and enforce workspace ownership on the M1 relations.

Revision ID: 0002_p1_workspaces
Revises: 0001_m1_core
"""

import sqlalchemy as sa

from alembic import op

revision: str = "0002_p1_workspaces"
down_revision: str = "0001_m1_core"
branch_labels: None = None
depends_on: None = None

# Keep this value stable across existing installations and fresh databases.
_LEGACY_ID = "a4fb6ccd-4bd8-4aae-a79d-89e506575011"
_TABLES = ("datasets", "dataset_versions", "dataset_items", "model_configs", "audit_events")
_SCOPED_UNIQUES = (
    ("datasets", "uq_datasets_name", "uq_datasets_workspace_id_name", ("name",)),
    (
        "dataset_versions",
        "uq_dataset_versions_dataset_id_version_no",
        "uq_dataset_versions_workspace_dataset_version",
        ("dataset_id", "version_no"),
    ),
    (
        "dataset_items",
        "uq_dataset_items_dataset_version_id_case_key",
        "uq_dataset_items_workspace_version_case_key",
        ("dataset_version_id", "case_key"),
    ),
    (
        "dataset_items",
        "uq_dataset_items_dataset_version_id_ordinal",
        "uq_dataset_items_workspace_version_ordinal",
        ("dataset_version_id", "ordinal"),
    ),
    (
        "model_configs",
        "uq_model_configs_config_key_revision",
        "uq_model_configs_workspace_id_config_key_revision",
        ("config_key", "revision"),
    ),
)
_PARENTS = (
    ("dataset_versions", "dataset_id", "datasets"),
    ("dataset_items", "dataset_version_id", "dataset_versions"),
)
_AUDIT_INDEX = "ix_audit_events_workspace_resource_created_at"


def upgrade() -> None:
    op.create_table(
        "workspaces",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("slug", sa.String(64), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_workspaces")),
        sa.UniqueConstraint("slug", name=op.f("uq_workspaces_slug")),
    )
    op.execute(
        "INSERT INTO workspaces (id, slug, name) "
        f"VALUES ('{_LEGACY_ID}', 'legacy', 'Legacy workspace')"
    )
    for table in _TABLES:
        op.add_column(table, sa.Column("workspace_id", sa.Uuid(), nullable=True))

    # ADD COLUMN holds an exclusive lock until commit. Disable only the append-only
    # trigger for the ownership backfill and restore it in the same transaction.
    op.execute("ALTER TABLE audit_events DISABLE TRIGGER audit_events_append_only")
    for table in _TABLES:
        op.execute(f"UPDATE {table} SET workspace_id = '{_LEGACY_ID}' WHERE workspace_id IS NULL")
    op.execute("ALTER TABLE audit_events ENABLE TRIGGER audit_events_append_only")

    null_checks = " OR ".join(
        f"EXISTS (SELECT 1 FROM {table} WHERE workspace_id IS NULL)" for table in _TABLES
    )
    op.execute(
        "DO $$ BEGIN "
        f"IF {null_checks} THEN "
        "RAISE EXCEPTION 'Workspace backfill left unowned rows' USING ERRCODE = '55000'; "
        "END IF; END $$"
    )
    for table in _TABLES:
        op.alter_column(table, "workspace_id", existing_type=sa.Uuid(), nullable=False)
        op.create_unique_constraint(f"uq_{table}_workspace_id_id", table, ["workspace_id", "id"])
        op.create_foreign_key(
            f"fk_{table}_workspace_id_workspaces",
            table,
            "workspaces",
            ["workspace_id"],
            ["id"],
            ondelete="RESTRICT",
        )
    for table, old, new, columns in _SCOPED_UNIQUES:
        op.create_unique_constraint(new, table, ["workspace_id", *columns])
        op.drop_constraint(old, table, type_="unique")
    for table, column, parent in _PARENTS:
        op.create_foreign_key(
            f"fk_{table}_workspace_{parent}",
            table,
            parent,
            ["workspace_id", column],
            ["workspace_id", "id"],
            ondelete="RESTRICT",
        )
        op.drop_constraint(f"fk_{table}_{column}_{parent}", table, type_="foreignkey")
    for table in ("datasets", "model_configs"):
        op.create_index(
            f"ix_{table}_workspace_created_at",
            table,
            ["workspace_id", sa.text("created_at DESC"), sa.text("id DESC")],
        )
    op.create_index(
        _AUDIT_INDEX,
        "audit_events",
        ["workspace_id", "resource_type", "resource_id", "created_at", "id"],
    )
    op.drop_index("ix_audit_events_resource_created_at", table_name="audit_events")


def downgrade() -> None:
    # Guard both ownership metadata and rows, even when a secondary workspace is empty.
    op.execute(f"LOCK TABLE {', '.join((*_TABLES, 'workspaces'))} IN ACCESS EXCLUSIVE MODE")
    non_legacy_checks = " OR ".join(
        f"EXISTS (SELECT 1 FROM {table} WHERE workspace_id <> '{_LEGACY_ID}')" for table in _TABLES
    )
    op.execute(
        "DO $$ BEGIN "
        f"IF EXISTS (SELECT 1 FROM workspaces WHERE id <> '{_LEGACY_ID}') "
        f"OR {non_legacy_checks} THEN "
        "RAISE EXCEPTION 'Cannot downgrade: workspace isolation would be lost' "
        "USING ERRCODE = '55000'; "
        "END IF; END $$"
    )
    for table, column, parent in reversed(_PARENTS):
        op.create_foreign_key(
            f"fk_{table}_{column}_{parent}", table, parent, [column], ["id"], ondelete="RESTRICT"
        )
        op.drop_constraint(f"fk_{table}_workspace_{parent}", table, type_="foreignkey")
    for table, old, new, columns in _SCOPED_UNIQUES:
        op.create_unique_constraint(old, table, list(columns))
        op.drop_constraint(new, table, type_="unique")
    for table in ("datasets", "model_configs"):
        op.drop_index(f"ix_{table}_workspace_created_at", table_name=table)
    op.drop_index(_AUDIT_INDEX, table_name="audit_events")
    op.create_index(
        "ix_audit_events_resource_created_at",
        "audit_events",
        ["resource_type", "resource_id", "created_at", "id"],
    )
    for table in reversed(_TABLES):
        op.drop_constraint(f"fk_{table}_workspace_id_workspaces", table, type_="foreignkey")
        op.drop_constraint(f"uq_{table}_workspace_id_id", table, type_="unique")
        op.drop_column(table, "workspace_id")
    op.drop_table("workspaces")
