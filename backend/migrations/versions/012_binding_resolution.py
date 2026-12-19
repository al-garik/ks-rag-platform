"""Fail-closed current eligibility and exact operation verification references."""

from alembic import op

revision = 's044_binding_resolution'
down_revision = 's043_binding_pools'
branch_labels = None
depends_on = None


def upgrade():
    op.execute('''ALTER TABLE model_binding
        ADD COLUMN enabled boolean NOT NULL DEFAULT false,
        ADD COLUMN hard_blocked boolean NOT NULL DEFAULT false''')
    op.execute('''ALTER TABLE model_endpoint
        ADD COLUMN trust_revoked boolean NOT NULL DEFAULT false,
        ADD COLUMN quarantined boolean NOT NULL DEFAULT false''')
    # No writer in this slice. One row means positive evidence of the base operation
    # only, never of optional features or of authority to send. The endpoint revision
    # fixes the credential reference; key rewrap does not change it.
    op.execute('''CREATE TABLE model_operation_verification (
        binding_id uuid NOT NULL,
        binding_version bigint NOT NULL,
        model_id uuid NOT NULL,
        model_version bigint NOT NULL,
        endpoint_id uuid NOT NULL,
        endpoint_version bigint NOT NULL,
        verified_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        PRIMARY KEY (binding_id, binding_version, model_id, model_version, endpoint_id, endpoint_version),
        FOREIGN KEY (binding_id, binding_version) REFERENCES model_binding_revision(id, version),
        FOREIGN KEY (model_id, model_version) REFERENCES model_registration_revision(id, version),
        FOREIGN KEY (endpoint_id, endpoint_version) REFERENCES model_endpoint_revision(endpoint_id, version)
    )''')


def downgrade():
    raise NotImplementedError('model verification and security state must not be discarded by downgrade')
