"""Staged S04-R1 conversion; no Alembic head until the single runtime cutover.

Run only after stopping obsolete senders and taking the enclosing schema
migration fence. Keep historical rows and opaque custody in their original tables.
"""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from .capacity import ACTIVE_SCHEMA, _ARBITRATION_KEY, _CHANNEL


R1_SCHEMA = 's04r1_managed_runtime'
CUTOVER_GRACE_MS = 1000

_POLICY = '''CREATE TABLE model_connection_policy (
    endpoint_id uuid PRIMARY KEY REFERENCES model_endpoint(id),
    policy_id uuid NOT NULL UNIQUE,
    base_url text NOT NULL CHECK (length(base_url) BETWEEN 1 AND 1024),
    trust text NOT NULL CHECK (trust IN ('local', 'external')),
    auth text NOT NULL CHECK (auth IN ('none', 'bearer', 'anthropic_key')),
    forwarding text NOT NULL CHECK (
        (trust='local' AND forwarding='local-only') OR
        (trust='external' AND forwarding='external' AND base_url LIKE 'https://%')),
    networks cidr[] NOT NULL CHECK (cardinality(networks) BETWEEN 1 AND 32),
    imported_revision bigint,
    FOREIGN KEY (endpoint_id, imported_revision) REFERENCES model_egress_approval(endpoint_id, endpoint_version)
)'''


def convert(connection: Connection):
    """Use in one transaction on the fenced 020 predecessor. No secret I/O."""
    for statement in ACTIVE_SCHEMA:
        connection.execute(text(statement))
    connection.execute(text('ALTER TABLE model_endpoint_revision ALTER COLUMN concurrency_cap DROP NOT NULL'))
    connection.execute(text('''ALTER TABLE model_registration_revision
        ADD COLUMN concurrency_cap integer CHECK (concurrency_cap > 0)'''))

    connection.execute(text(_POLICY))
    connection.execute(text('''CREATE TRIGGER managed_connection_policy_fence
        BEFORE INSERT OR UPDATE OR DELETE OR TRUNCATE ON model_connection_policy
        FOR EACH STATEMENT EXECUTE FUNCTION model_gateway_policy_fence()'''))
    # No approval inferred from configuration alone, historical revision,
    # hostname, or reachability. Missing/drifted or hard-blocked policy stays denied.
    connection.execute(text('''INSERT INTO model_connection_policy
        (endpoint_id,policy_id,base_url,trust,auth,forwarding,networks,imported_revision)
        SELECT a.endpoint_id,a.approval_id,a.base_url,a.trust,a.auth,a.forwarding,a.networks,a.endpoint_version
        FROM model_egress_approval a
        JOIN model_endpoint e ON (e.id,e.version)=(a.endpoint_id,a.endpoint_version)
        JOIN model_endpoint_revision r ON (r.endpoint_id,r.version)=(e.id,e.version)
        WHERE NOT e.trust_revoked AND NOT e.quarantined
          AND (a.base_url,a.trust,a.auth)=(r.config->>'base_url',r.config->>'trust',r.config->>'auth')
          AND ((a.trust='local' AND a.forwarding='local-only') OR
               (a.trust='external' AND a.forwarding='external' AND a.base_url LIKE 'https://%'))'''))

    connection.execute(text('''ALTER TABLE model_gateway_operation
        ADD COLUMN r1_marked_at timestamptz,
        ADD COLUMN r1_state text CHECK (r1_state IN ('closed-unsent', 'unknown'))'''))
    connection.execute(text('''UPDATE model_gateway_operation SET r1_marked_at=statement_timestamp(),
        r1_state=CASE WHEN attempt_id IS NULL THEN 'closed-unsent' ELSE 'unknown' END
        WHERE completed_at IS NULL'''))
    # Old durable effects may still exist remotely. Never expose a dispatchable
    # lease or copy an old installation-wide charge into current admission.
    connection.execute(text('''INSERT INTO model_capacity_ticket
        (id,worker,actor,resources,enqueued_at,queue_until,execute_ms,dispatch_until,release_until)
        SELECT o.attempt_id,o.sender_id,o.actor_id,array_agg(r.scope || ':' || r.resource_id ORDER BY r.scope,r.resource_id),
            o.r1_marked_at,o.r1_marked_at + interval '1 millisecond',1,
            o.r1_marked_at,o.r1_marked_at + :grace * interval '1 millisecond'
        FROM model_gateway_operation o JOIN model_gateway_reservation r USING (attempt_id)
        WHERE o.r1_state='unknown' AND r.scope IN ('endpoint','pool')
        GROUP BY o.attempt_id,o.sender_id,o.actor_id,o.r1_marked_at'''), {'grace': CUTOVER_GRACE_MS})

    # These stable registry writes already take the installation fence in the
    # existing gateway_policy_fence trigger, which sorts before this trigger.
    # Queue arbitration never takes an installation lock. Notifications are
    # emitted only when the writer commits, including edits made by operators.
    connection.execute(text(f'''CREATE FUNCTION model_r1_capacity_policy_change() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            PERFORM pg_advisory_xact_lock({_ARBITRATION_KEY});
            PERFORM pg_notify('{_CHANNEL}', '');
            RETURN NULL;
        END
    $$'''))
    for table in ('model_endpoint', 'model_endpoint_revision', 'model_registration', 'model_registration_revision',
                  'model_capacity_pool', 'model_binding', 'model_binding_revision'):
        connection.execute(text(f'''CREATE TRIGGER model_r1_capacity_policy_change
            BEFORE INSERT OR UPDATE OR DELETE OR TRUNCATE ON {table}
            FOR EACH STATEMENT EXECUTE FUNCTION model_r1_capacity_policy_change()'''))

    # Fail closed if superseded code still attempts to start/write a legacy
    # effect or change the old policy after cutover. History remains readable.
    connection.execute(text('''CREATE FUNCTION model_r1_legacy_readonly() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'superseded model runtime' USING ERRCODE='55000';
        END
    $$'''))
    for table in ('model_gateway_operation', 'model_gateway_reservation', 'model_gateway_reconciliation',
                  'model_egress_approval'):
        connection.execute(text(f'''CREATE TRIGGER model_r1_legacy_readonly
            BEFORE INSERT OR UPDATE OR DELETE OR TRUNCATE ON {table}
            FOR EACH STATEMENT EXECUTE FUNCTION model_r1_legacy_readonly()'''))
