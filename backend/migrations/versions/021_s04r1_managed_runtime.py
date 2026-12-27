"""Convert to the sole managed runtime; preserve legacy history and custody."""

from alembic import context, op

from backend.app.model_registry.runtime_migration import convert


revision = 's04r1_managed_runtime'
down_revision = 's045d_resource_capacity'
branch_labels = None
depends_on = None


def upgrade():
    convert(op.get_bind(), preview_fingerprint=context.config.attributes.get('r1_preview_fingerprint'))


def downgrade():
    raise NotImplementedError('do not reactivate retired send authority')
