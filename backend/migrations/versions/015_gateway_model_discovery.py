"""Bounded model suggestions on the existing endpoint effect receipt."""

from alembic import op

revision = 's045d_model_discovery'
down_revision = 's045d_local_recovery'
branch_labels = None
depends_on = None


def upgrade():
    op.execute('''ALTER TABLE model_gateway_operation
        DROP CONSTRAINT model_gateway_operation_probe_check,
        ADD CHECK (probe IN ('basic', 'stream', 'model-list', 'discover')),
        ADD COLUMN catalog jsonb,
        ADD CHECK (catalog IS NULL OR (probe='discover' AND attempt_id IS NOT NULL
            AND completed_at IS NOT NULL AND code IS NOT DISTINCT FROM 'verified'
            AND jsonb_typeof(catalog)='object' AND octet_length(catalog::text)<=70000))''')


def downgrade():
    raise NotImplementedError('discovery receipts must not be discarded')
