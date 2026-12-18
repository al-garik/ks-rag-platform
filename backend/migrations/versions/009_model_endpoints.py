"""S04.2b endpoint heads, immutable revisions/audit and credential envelopes."""

from alembic import op

revision = 's042b_endpoints'
down_revision = 's042a_pools'
branch_labels = None
depends_on = None


def upgrade():
    op.execute('''
        CREATE TABLE model_endpoint (
            id uuid PRIMARY KEY,
            version bigint NOT NULL CHECK (version >= 1)
        )
    ''')
    op.execute('''
        CREATE TABLE model_endpoint_credential (
            endpoint_id uuid NOT NULL REFERENCES model_endpoint(id),
            version bigint NOT NULL CHECK (version >= 1),
            state text NOT NULL CHECK (state IN ('current', 'superseded', 'revoked')),
            format integer NOT NULL CHECK (format = 1),
            key_id uuid NOT NULL,
            nonce bytea NOT NULL CHECK (octet_length(nonce) = 12),
            ciphertext bytea NOT NULL CHECK (octet_length(ciphertext) BETWEEN 17 AND 16400),
            PRIMARY KEY (endpoint_id, version)
        )
    ''')
    op.execute('''
        CREATE UNIQUE INDEX model_endpoint_current_credential
            ON model_endpoint_credential (endpoint_id) WHERE state = 'current'
    ''')
    op.execute('''
        CREATE TABLE model_endpoint_revision (
            endpoint_id uuid NOT NULL REFERENCES model_endpoint(id),
            version bigint NOT NULL CHECK (version >= 1),
            actor_id uuid NOT NULL REFERENCES identity_account(id),
            occurred_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            pool_id uuid REFERENCES model_capacity_pool(id),
            concurrency_cap integer NOT NULL CHECK (concurrency_cap > 0),
            credential_version bigint,
            credential_action text NOT NULL CHECK (credential_action IN ('unchanged', 'replace', 'remove')),
            config jsonb NOT NULL CHECK (jsonb_typeof(config) = 'object'),
            PRIMARY KEY (endpoint_id, version),
            FOREIGN KEY (endpoint_id, credential_version) REFERENCES model_endpoint_credential(endpoint_id, version)
        )
    ''')
    op.execute('''
        ALTER TABLE model_endpoint ADD CONSTRAINT model_endpoint_current_revision
        FOREIGN KEY (id, version) REFERENCES model_endpoint_revision(endpoint_id, version)
        DEFERRABLE INITIALLY DEFERRED
    ''')


def downgrade():
    raise NotImplementedError('endpoint history and custody must not be discarded by downgrade')
