"""Use endpoint capacity and optional binding pools; keep prior audit history."""

from alembic import op

revision = 's043_binding_pools'
down_revision = 's043_model_bindings'
branch_labels = None
depends_on = None


def upgrade():
    op.execute('ALTER TABLE model_binding_revision RENAME COLUMN deployment_id TO legacy_deployment_id')
    op.execute('ALTER TABLE model_binding_revision ALTER COLUMN legacy_deployment_id DROP NOT NULL')
    op.execute('ALTER TABLE model_binding_revision ADD COLUMN pool_id uuid REFERENCES model_capacity_pool(id)')
    op.execute('''ALTER TABLE model_binding_revision ADD CHECK (legacy_deployment_id IS NULL OR pool_id IS NULL)''')
    # Archived deployment tables remain reachable by historical foreign keys only.
    # Old heads must be reviewed explicitly; never infer or broaden their capacity.


def downgrade():
    raise NotImplementedError('model configuration history must not be discarded by downgrade')
