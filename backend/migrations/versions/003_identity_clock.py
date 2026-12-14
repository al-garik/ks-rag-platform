"""Persist a nondecreasing identity clock without replacing existing authority."""

from alembic import op

revision = "s021_clock"
down_revision = "s021_identity"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE identity_clock (
            singleton boolean PRIMARY KEY REFERENCES identity_installation(singleton) CHECK (singleton),
            observed_at timestamptz NOT NULL
        )
    """)
    # The previous revision did not record expired observations. Retire its
    # short-lived authority conservatively rather than import it across a clock rollback.
    # Keep accounts, credentials, initialized state, claims and operation receipts.
    op.execute("""
        INSERT INTO identity_clock(singleton, observed_at)
        SELECT singleton, clock_timestamp() FROM identity_installation
    """)
    op.execute("""
        UPDATE identity_session SET idle_until = least(idle_until, observed_at),
            fresh_until = least(fresh_until, observed_at)
        FROM identity_clock
    """)
    op.execute("""
        UPDATE identity_bootstrap SET expires_at = least(expires_at, observed_at),
            armed_at = least(armed_at, observed_at - interval '1 microsecond')
        FROM identity_clock
    """)


def downgrade():
    raise NotImplementedError("identity clock cannot be reverted to a rollback-sensitive authority")
