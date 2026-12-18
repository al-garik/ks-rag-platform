"""S04.2a: capacity pool configuration and committed revision audit."""

from alembic import op

revision = "s042a_pools"
down_revision = "s032_teams"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE model_capacity_pool (
            id uuid PRIMARY KEY,
            name text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 128),
            description text NOT NULL CHECK (char_length(description) <= 512),
            concurrency_cap integer NOT NULL CHECK (concurrency_cap > 0),
            enabled boolean NOT NULL,
            version bigint NOT NULL CHECK (version >= 1)
        )
    """)
    op.execute("CREATE INDEX model_capacity_pool_by_name ON model_capacity_pool (name, id)")
    op.execute("""
        CREATE TABLE model_capacity_pool_audit (
            pool_id uuid NOT NULL REFERENCES model_capacity_pool(id),
            version bigint NOT NULL CHECK (version >= 1),
            actor_id uuid NOT NULL REFERENCES identity_account(id),
            occurred_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            name text NOT NULL,
            description text NOT NULL,
            concurrency_cap integer NOT NULL CHECK (concurrency_cap > 0),
            enabled boolean NOT NULL,
            PRIMARY KEY (pool_id, version)
        )
    """)


def downgrade():
    raise NotImplementedError("capacity pool audit must not be discarded by downgrade")
