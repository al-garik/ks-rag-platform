"""Bounded observations for incomplete saved embedding bindings."""

from alembic import op

revision = 's045d_embedding_shape'
down_revision = 's045d_tei_inspection'
branch_labels = None
depends_on = None


def upgrade():
    op.execute('''ALTER TABLE model_gateway_operation
        DROP CONSTRAINT model_gateway_operation_probe_check,
        ADD CHECK (probe IN ('basic', 'stream', 'model-list', 'discover', 'vision', 'tool-call', 'tool-result', 'tei-info', 'embedding-shape')),
        ADD COLUMN embedding_shape jsonb,
        ADD CHECK (embedding_shape IS NULL OR (probe='embedding-shape' AND attempt_id IS NOT NULL AND completed_at IS NOT NULL
            AND code IS NOT DISTINCT FROM 'verified' AND jsonb_typeof(embedding_shape)='object'
            AND octet_length(embedding_shape::text)<=256))''')


def downgrade():
    raise NotImplementedError('embedding inspection receipts must not be discarded')
