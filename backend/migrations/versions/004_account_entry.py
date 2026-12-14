"""S02.3: invitation and recovery proof authority; retain existing identities."""

from alembic import op

revision = "s023_entry"
down_revision = "s021_clock"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE identity_entry_proof (
            id uuid PRIMARY KEY,
            purpose text NOT NULL CHECK (purpose IN ('invite', 'recovery')),
            digest bytea NOT NULL UNIQUE CHECK (octet_length(digest) = 32),
            issuer_id uuid REFERENCES identity_account(id),
            target_id uuid REFERENCES identity_account(id),
            assigned_role text CHECK (assigned_role IN ('admin', 'user')),
            team_id uuid REFERENCES identity_team(id),
            bound_login varchar(64) COLLATE "C" CHECK (bound_login ~ '^[a-z0-9][a-z0-9._-]{1,62}[a-z0-9]$'),
            issued_at timestamptz NOT NULL,
            expires_at timestamptz NOT NULL CHECK (expires_at > issued_at),
            closed_as text CHECK (closed_as IN ('revoked', 'redeemed')),
            CHECK ((purpose = 'invite' AND issuer_id IS NOT NULL AND target_id IS NULL
                    AND assigned_role IS NOT NULL AND (assigned_role <> 'admin' OR bound_login IS NOT NULL))
                OR (purpose = 'recovery' AND target_id IS NOT NULL AND assigned_role IS NULL
                    AND team_id IS NULL AND bound_login IS NULL))
        )
    """)
    op.execute("CREATE INDEX identity_entry_proof_expiry ON identity_entry_proof(expires_at)")
    op.execute("CREATE INDEX identity_entry_proof_issuer ON identity_entry_proof(issuer_id) WHERE closed_as IS NULL")
    op.execute("CREATE INDEX identity_entry_proof_team ON identity_entry_proof(team_id) WHERE closed_as IS NULL")
    op.execute("""
        CREATE UNIQUE INDEX identity_entry_one_reset ON identity_entry_proof(target_id)
        WHERE purpose = 'recovery' AND closed_as IS NULL
    """)
    op.execute("""
        ALTER TABLE identity_audit DROP CONSTRAINT identity_audit_action_check,
            DROP CONSTRAINT identity_audit_reason_check,
            ADD COLUMN proof_id uuid,
            ADD COLUMN target_id uuid REFERENCES identity_account(id),
            ADD COLUMN assigned_role text CHECK (assigned_role IN ('admin', 'user')),
            ADD COLUMN team_id uuid REFERENCES identity_team(id),
            ADD COLUMN bound_login varchar(64) COLLATE "C",
            ADD CONSTRAINT identity_audit_action_check CHECK (action IN (
                'arm', 'setup', 'login', 'logout', 'reauthenticate', 'password-change', 'repair-admin',
                'invite-issue', 'invite-revoke', 'invite-redeem',
                'recovery-issue', 'recovery-revoke', 'recovery-redeem')),
            ADD CONSTRAINT identity_audit_reason_check CHECK (reason IN (
                'initial-setup', 'replace-proof', 'proof-redeemed', 'password-verified', 'user-request',
                'invite-request', 'recovery-request', 'revoke-proof', 'credential-lost',
                'credential-compromised', 'no-eligible-admin'))
    """)
    # Non-bearer operation identity and repair-account origin outlive audit retention.
    op.execute("""
        CREATE TABLE identity_operator_receipt (
            operation_id uuid PRIMARY KEY,
            installation_id uuid NOT NULL REFERENCES identity_installation(id),
            target_id uuid NOT NULL REFERENCES identity_account(id),
            operator_uid bigint NOT NULL,
            action text NOT NULL CHECK (action IN ('repair-admin', 'recovery-issue')),
            reason text NOT NULL CHECK ((action = 'repair-admin' AND reason = 'no-eligible-admin') OR
                (action = 'recovery-issue' AND reason IN ('credential-lost', 'credential-compromised')))
        )
    """)
    op.execute("CREATE INDEX identity_repair_origin ON identity_operator_receipt(target_id) WHERE action = 'repair-admin'")
    op.execute("""
        ALTER TABLE identity_limit_lane DROP CONSTRAINT identity_limit_lane_lane_check,
            ADD CHECK (lane IN ('login', 'setup', 'fresh', 'invite', 'recovery', 'invalid-proof', 'issue'))
    """)
    op.execute("INSERT INTO identity_limit_lane VALUES ('invite'), ('recovery'), ('invalid-proof'), ('issue')")
    # S03 administration must take the installation fence before account/team locks.
    # Even disable/enable or demote/promote cycles cannot resurrect a proof.
    op.execute("""
        CREATE FUNCTION identity_close_account_proofs() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            UPDATE identity_entry_proof SET closed_as = 'revoked'
            WHERE closed_as IS NULL AND (
                target_id = NEW.id OR (issuer_id = NEW.id AND OLD.active AND OLD.platform_role = 'admin'
                                       AND (NOT NEW.active OR NEW.platform_role <> 'admin')));
            RETURN NULL;
        END
        $$
    """)
    op.execute("""
        CREATE TRIGGER identity_close_account_proofs AFTER UPDATE ON identity_account
        FOR EACH ROW WHEN (OLD.auth_epoch IS DISTINCT FROM NEW.auth_epoch)
        EXECUTE FUNCTION identity_close_account_proofs()
    """)
    op.execute("""
        CREATE FUNCTION identity_close_team_proofs() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            UPDATE identity_entry_proof SET closed_as = 'revoked' WHERE team_id = NEW.id AND closed_as IS NULL;
            RETURN NULL;
        END
        $$
    """)
    op.execute("""
        CREATE TRIGGER identity_close_team_proofs AFTER UPDATE ON identity_team
        FOR EACH ROW WHEN (OLD.active AND NOT NEW.active)
        EXECUTE FUNCTION identity_close_team_proofs()
    """)


def downgrade():
    raise NotImplementedError("account entry authority cannot be reverted to the prior revision")
