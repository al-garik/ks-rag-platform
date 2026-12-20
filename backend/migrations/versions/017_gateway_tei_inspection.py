"""Bounded TEI metadata on the same endpoint verification ledger."""

from alembic import op

revision = 's045d_tei_inspection'
down_revision = 's045d_chat_capabilities'
branch_labels = None
depends_on = None


def upgrade():
    op.execute('''ALTER TABLE model_gateway_operation
        DROP CONSTRAINT model_gateway_operation_probe_check,
        ADD CHECK (probe IN ('basic', 'stream', 'model-list', 'discover', 'vision', 'tool-call', 'tool-result', 'tei-info')),
        ADD COLUMN tei_metadata jsonb,
        ADD CHECK (tei_metadata IS NULL OR (probe='tei-info' AND attempt_id IS NOT NULL AND completed_at IS NOT NULL
            AND code IS NOT DISTINCT FROM 'verified' AND jsonb_typeof(tei_metadata)='object'
            AND octet_length(tei_metadata::text)<=4096))''')


def downgrade():
    raise NotImplementedError('TEI inspection receipts must not be discarded')
