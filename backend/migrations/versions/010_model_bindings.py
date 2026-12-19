"""S04.3 serving deployments, registered models and operation binding revisions."""

from alembic import op

revision = 's043_model_bindings'
down_revision = 's042b_endpoints'
branch_labels = None
depends_on = None


def upgrade():
    for table, head, fields in (
        ('model_deployment', '', '''name text NOT NULL, concurrency_cap integer NOT NULL CHECK (concurrency_cap > 0),
            enabled boolean NOT NULL, pool_id uuid REFERENCES model_capacity_pool(id)'''),
        ('model_registration', '', 'name text NOT NULL, provider_model_id text NOT NULL, model_revision text'),
        ('model_binding', ', model_id uuid NOT NULL REFERENCES model_registration(id)', '''
            endpoint_id uuid NOT NULL REFERENCES model_endpoint(id),
            deployment_id uuid NOT NULL REFERENCES model_deployment(id),
            operation text NOT NULL CHECK (operation IN ('chat', 'dense_embedding', 'learned_sparse_embedding', 'rerank')),
            adapter_id text NOT NULL, adapter_version integer NOT NULL CHECK (adapter_version > 0),
            path text NOT NULL, settings jsonb NOT NULL CHECK (jsonb_typeof(settings) = 'object')'''),
    ):
        op.execute(f'''CREATE TABLE {table} (
            id uuid PRIMARY KEY, version bigint NOT NULL CHECK (version > 0){head}
        )''')
        op.execute(f'''CREATE TABLE {table}_revision (
            id uuid NOT NULL REFERENCES {table}(id), version bigint NOT NULL CHECK (version > 0),
            actor_id uuid NOT NULL REFERENCES identity_account(id), occurred_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            {fields}, PRIMARY KEY (id, version)
        )''')
        op.execute(f'''ALTER TABLE {table} ADD FOREIGN KEY (id, version)
            REFERENCES {table}_revision(id, version) DEFERRABLE INITIALLY DEFERRED''')
    op.execute('CREATE INDEX model_binding_registration ON model_binding (model_id, id)')


def downgrade():
    raise NotImplementedError('model configuration history must not be discarded by downgrade')
