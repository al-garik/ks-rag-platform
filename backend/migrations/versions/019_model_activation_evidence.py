"""Attribute explicit model activation to the exact Gateway evidence."""

from alembic import op

revision = 's045d_activation_evidence'
down_revision = 's045d_embedding_shape'
branch_labels = None

def upgrade():
    op.execute('''ALTER TABLE model_operation_verification
        ADD COLUMN activated_by uuid REFERENCES identity_account(id),
        ADD COLUMN basic_receipt uuid REFERENCES model_gateway_operation(id),
        ADD COLUMN capability_receipts uuid[],
        ADD CHECK ((activated_by IS NULL) = (basic_receipt IS NULL) AND
                   (activated_by IS NULL) = (capability_receipts IS NULL) AND
                   cardinality(capability_receipts) <= 3)''')


def downgrade():
    raise NotImplementedError('do not discard the activation audit')
