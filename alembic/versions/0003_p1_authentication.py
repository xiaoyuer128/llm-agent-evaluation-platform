"""Add local account and session tables and preserve historical audit provenance."""

from alembic import op

revision = "0003_p1_authentication"
down_revision = "0002_p1_workspaces"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE users (
            id uuid CONSTRAINT pk_users PRIMARY KEY DEFAULT gen_random_uuid(),
            login_name varchar(64) NOT NULL CONSTRAINT uq_users_login_name UNIQUE,
            password_hash text NOT NULL,
            disabled_at timestamptz,
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT ck_users_login_name_normalized
                CHECK (login_name <> '' AND login_name = lower(btrim(login_name))),
            CONSTRAINT ck_users_argon2id CHECK (password_hash LIKE '$argon2id$%')
        )
    """)
    op.execute("""
        CREATE TABLE user_sessions (
            id uuid CONSTRAINT pk_user_sessions PRIMARY KEY DEFAULT gen_random_uuid(),
            user_id uuid NOT NULL CONSTRAINT fk_user_sessions_user_id_users
                REFERENCES users(id) ON DELETE RESTRICT,
            token_digest bytea NOT NULL CONSTRAINT uq_user_sessions_token_digest UNIQUE,
            csrf_digest bytea NOT NULL,
            expires_at timestamptz NOT NULL,
            revoked_at timestamptz,
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT ck_user_sessions_digest_length
                CHECK (octet_length(token_digest) = 32 AND octet_length(csrf_digest) = 32),
            CONSTRAINT ck_user_sessions_expiration CHECK (expires_at > created_at)
        )
    """)
    op.create_index("ix_user_sessions_user_expiry", "user_sessions", ["user_id", "expires_at"])
    op.create_index("ix_user_sessions_expires_at", "user_sessions", ["expires_at"])
    op.execute("""
        CREATE TABLE auth_login_buckets (
            scope varchar(6) NOT NULL,
            key_digest bytea NOT NULL,
            window_started_at timestamptz NOT NULL,
            attempt_count integer NOT NULL,
            expires_at timestamptz NOT NULL,
            CONSTRAINT pk_auth_login_buckets PRIMARY KEY (scope, key_digest, window_started_at),
            CONSTRAINT ck_auth_login_buckets_scope CHECK (scope IN ('origin', 'login')),
            CONSTRAINT ck_auth_login_buckets_digest_length CHECK (octet_length(key_digest) = 32),
            CONSTRAINT ck_auth_login_buckets_attempt_count CHECK (
                (scope = 'origin' AND attempt_count BETWEEN 1 AND 30)
                OR (scope = 'login' AND attempt_count BETWEEN 1 AND 5)
            ),
            CONSTRAINT ck_auth_login_buckets_expiration
                CHECK (expires_at = window_started_at + interval '15 minutes')
        )
    """)
    op.create_index("ix_auth_login_buckets_expires_at", "auth_login_buckets", ["expires_at"])
    op.execute("""
        CREATE TABLE workspace_members (
            workspace_id uuid NOT NULL CONSTRAINT fk_workspace_members_workspace_id_workspaces
                REFERENCES workspaces(id) ON DELETE RESTRICT,
            user_id uuid NOT NULL CONSTRAINT fk_workspace_members_user_id_users
                REFERENCES users(id) ON DELETE RESTRICT,
            role varchar(8) NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT pk_workspace_members PRIMARY KEY (workspace_id, user_id),
            CONSTRAINT ck_workspace_members_role CHECK (role IN ('viewer', 'operator', 'admin'))
        )
    """)
    op.create_index(
        "ix_workspace_members_user_workspace", "workspace_members", ["user_id", "workspace_id"]
    )
    op.execute("""
        CREATE INDEX ix_workspace_members_workspace_created_user
            ON workspace_members (workspace_id, created_at DESC, user_id DESC)
    """)
    op.execute("""
        CREATE INDEX ix_workspace_members_workspace_role_created_user
            ON workspace_members (workspace_id, role, created_at DESC, user_id DESC)
    """)
    op.execute("""
        CREATE TABLE legacy_actor_mappings (
            workspace_id uuid NOT NULL CONSTRAINT fk_legacy_actor_mappings_workspace_id_workspaces
                REFERENCES workspaces(id) ON DELETE RESTRICT,
            original_actor_id uuid NOT NULL,
            source varchar(32) NOT NULL,
            migration_revision varchar(32) NOT NULL,
            mapped_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT pk_legacy_actor_mappings PRIMARY KEY (workspace_id, original_actor_id),
            CONSTRAINT ck_legacy_actor_mappings_source CHECK (source = 'pre_authentication')
        )
    """)
    # PostgreSQL's constant column default supplies legacy provenance to existing tuples.
    op.execute(
        "ALTER TABLE audit_events ADD COLUMN actor_kind varchar(10) NOT NULL DEFAULT 'legacy'"
    )
    op.create_check_constraint(
        op.f("ck_audit_events_actor_kind"),
        "audit_events",
        "actor_kind IN ('legacy', 'user', 'dev_bearer')",
    )
    op.alter_column("audit_events", "actor_kind", server_default=None)
    op.execute("""
        INSERT INTO legacy_actor_mappings (workspace_id, original_actor_id, source, migration_revision)
        SELECT workspace_id, actor_id, 'pre_authentication', '0003_p1_authentication'
        FROM (
            SELECT workspace_id, actor_id FROM audit_events
            UNION SELECT workspace_id, created_by FROM datasets
        ) AS historical_actors
    """)


def downgrade() -> None:
    op.execute(
        "LOCK TABLE users, user_sessions, workspace_members, auth_login_buckets, "
        "legacy_actor_mappings, audit_events IN ACCESS EXCLUSIVE MODE"
    )
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM users)
                OR EXISTS (SELECT 1 FROM auth_login_buckets)
                OR EXISTS (SELECT 1 FROM audit_events WHERE actor_kind <> 'legacy')
            THEN
                RAISE EXCEPTION 'Cannot downgrade: authentication data or audit provenance would be lost'
                USING ERRCODE = '55000';
            END IF;
        END $$
    """)
    op.drop_column("audit_events", "actor_kind")
    op.drop_table("legacy_actor_mappings")
    op.drop_table("workspace_members")
    op.drop_table("auth_login_buckets")
    op.drop_table("user_sessions")
    op.drop_table("users")
