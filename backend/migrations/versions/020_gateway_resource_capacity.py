"""Reserve capacity only on configured endpoint and pool resources."""

from alembic import op

revision = 's045d_resource_capacity'
down_revision = 's045d_activation_evidence'
branch_labels = None
depends_on = None


def upgrade():
    # Keep historical charges with their attempts until ordinary settlement.
    # Enforce the new scopes on writes, including from obsolete senders.
    op.execute('''ALTER TABLE model_gateway_reservation
        ADD CONSTRAINT gateway_reservation_current_scope
        CHECK (scope IN ('endpoint', 'pool')) NOT VALID''')
    op.execute("COMMENT ON TABLE model_gateway_limit IS 'Retired installation-wide policy; not used for admission'")


def downgrade():
    raise NotImplementedError('do not reintroduce a capacity scope absent from current durable attempts')
