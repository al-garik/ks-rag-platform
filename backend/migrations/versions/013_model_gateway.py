"""One durable model effect ledger and exact operator egress approvals."""

from alembic import op

revision = 's045c_model_gateway'
down_revision = 's044_binding_resolution'
branch_labels = None
depends_on = None


def upgrade():
    op.execute('''CREATE TABLE model_gateway_limit (
        singleton boolean PRIMARY KEY CHECK (singleton),
        concurrency_cap integer NOT NULL CHECK (concurrency_cap > 0),
        enabled boolean NOT NULL
    )''')
    op.execute('INSERT INTO model_gateway_limit VALUES (true, 1, true)')
    op.execute('''CREATE TABLE model_egress_approval (
        endpoint_id uuid NOT NULL,
        endpoint_version bigint NOT NULL,
        base_url text NOT NULL CHECK (length(base_url) BETWEEN 1 AND 1024),
        trust text NOT NULL CHECK (trust IN ('local', 'external')),
        auth text NOT NULL CHECK (auth IN ('none', 'bearer', 'anthropic_key')),
        forwarding text NOT NULL CHECK (forwarding IN ('local-only', 'external')),
        networks cidr[] NOT NULL CHECK (cardinality(networks) BETWEEN 1 AND 32),
        approval_id uuid NOT NULL DEFAULT gen_random_uuid(),
        PRIMARY KEY (endpoint_id, endpoint_version),
        FOREIGN KEY (endpoint_id, endpoint_version) REFERENCES model_endpoint_revision(endpoint_id, version)
    )''')
    # Operator SQL policy changes participate in the same serialization order
    # as application registry changes and authorization, even across processes.
    op.execute('''CREATE FUNCTION model_gateway_policy_fence() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            PERFORM 1 FROM identity_installation WHERE singleton FOR NO KEY UPDATE;
            RETURN NULL;
        END
    $$''')
    for table in ('model_gateway_limit', 'model_egress_approval', 'model_binding', 'model_registration',
                  'model_endpoint', 'model_endpoint_credential', 'model_capacity_pool',
                  'model_binding_revision', 'model_registration_revision', 'model_endpoint_revision'):
        op.execute(f'''CREATE TRIGGER gateway_policy_fence BEFORE INSERT OR UPDATE OR DELETE OR TRUNCATE
            ON {table} FOR EACH STATEMENT EXECUTE FUNCTION model_gateway_policy_fence()''')
    op.execute('''CREATE FUNCTION model_egress_approval_revision() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            NEW.approval_id := gen_random_uuid();
            RETURN NEW;
        END
    $$''')
    op.execute('''CREATE TRIGGER gateway_approval_revision BEFORE INSERT OR UPDATE ON model_egress_approval
        FOR EACH ROW EXECUTE FUNCTION model_egress_approval_revision()''')
    op.execute('''CREATE TABLE model_gateway_operation (
        id uuid PRIMARY KEY,
        actor_id uuid NOT NULL REFERENCES identity_account(id),
        pin jsonb NOT NULL CHECK (jsonb_typeof(pin) = 'object'),
        approval jsonb NOT NULL CHECK (jsonb_typeof(approval) = 'object'),
        probe text NOT NULL CHECK (probe IN ('basic', 'stream', 'model-list')),
        expires_at timestamptz NOT NULL,
        attempt_id uuid UNIQUE CHECK (attempt_id <> id),
        sender_id uuid,
        authorized_at timestamptz,
        completed_at timestamptz,
        cancel_requested boolean NOT NULL DEFAULT false,
        code text CHECK (length(code) BETWEEN 1 AND 80),
        CHECK ((attempt_id IS NULL) = (authorized_at IS NULL)),
        CHECK ((attempt_id IS NULL) = (sender_id IS NULL)),
        CHECK (completed_at IS NULL OR code IS NOT NULL)
    )''')
    op.execute('''CREATE TABLE model_gateway_reservation (
        attempt_id uuid NOT NULL REFERENCES model_gateway_operation(attempt_id),
        scope text NOT NULL CHECK (scope IN ('global', 'endpoint', 'pool')),
        resource_id uuid NOT NULL,
        PRIMARY KEY (attempt_id, scope, resource_id)
    )''')
    op.execute('CREATE INDEX model_gateway_occupancy ON model_gateway_reservation (scope, resource_id)')
    op.execute('''CREATE TABLE model_gateway_reconciliation (
        attempt_id uuid PRIMARY KEY REFERENCES model_gateway_operation(attempt_id),
        operator_id uuid NOT NULL REFERENCES identity_account(id),
        evidence_id uuid NOT NULL UNIQUE,
        occurred_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        resolution text NOT NULL CHECK (resolution IN ('confirmed-termination', 'operator-reset'))
    )''')


def downgrade():
    raise NotImplementedError('model effect and uncertain reservation history must not be discarded')
