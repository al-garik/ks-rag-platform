"""Opt exact operator approvals into the single-host recovery procedure."""

from alembic import op

revision = 's045d_local_recovery'
down_revision = 's045c_model_gateway'
branch_labels = None
depends_on = None


def upgrade():
    op.execute('''ALTER TABLE model_egress_approval
        ADD COLUMN local_recovery_required boolean NOT NULL DEFAULT false,
        ADD CHECK (NOT local_recovery_required OR (trust='local' AND forwarding='local-only'))''')

    op.execute('''ALTER TABLE model_gateway_operation
        ADD COLUMN recovery_lock text,
        ADD CHECK ((recovery_lock IS NOT NULL) =
            (attempt_id IS NOT NULL AND COALESCE(approval->>'local_recovery_required' = 'true', false))),
        ADD CHECK (length(recovery_lock) BETWEEN 1 AND 160)''')


def downgrade():
    raise NotImplementedError('do not remove a required route recovery policy')
