"""Distinct receipts for chat tests of declared capabilities."""

from alembic import op

revision = 's045d_chat_capabilities'
down_revision = 's045d_model_discovery'
branch_labels = None
depends_on = None


def upgrade():
    op.execute('''ALTER TABLE model_gateway_operation
        DROP CONSTRAINT model_gateway_operation_probe_check,
        ADD CHECK (probe IN ('basic', 'stream', 'model-list', 'discover', 'vision', 'tool-call', 'tool-result'))''')


def downgrade():
    raise NotImplementedError('capability receipts must not be discarded')
