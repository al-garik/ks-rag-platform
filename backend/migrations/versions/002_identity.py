"""S02.1: installation fence, account authority, sessions and admission."""

from alembic import op

revision = "s021_identity"
down_revision = "s012_base"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE identity_installation (
            singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
            id uuid UNIQUE NOT NULL DEFAULT gen_random_uuid(),
            initialized_at timestamptz,
            runtime_fence text,
            pressure_key bytea NOT NULL DEFAULT (uuid_send(gen_random_uuid()) || uuid_send(gen_random_uuid())),
            CHECK (initialized_at IS NULL OR runtime_fence IS NOT NULL)
        )
    """)
    op.execute("INSERT INTO identity_installation DEFAULT VALUES")
    op.execute("""
        CREATE FUNCTION identity_installation_guard() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'DELETE' OR OLD.id <> NEW.id OR OLD.singleton <> NEW.singleton
                OR OLD.pressure_key <> NEW.pressure_key
                OR (OLD.initialized_at IS NOT NULL AND NEW.initialized_at IS DISTINCT FROM OLD.initialized_at)
                OR (OLD.runtime_fence IS NOT NULL AND NEW.runtime_fence IS DISTINCT FROM OLD.runtime_fence) THEN
                RAISE EXCEPTION 'installation fence cannot be reopened or reassigned';
            END IF;
            RETURN NEW;
        END
        $$
    """)
    op.execute("""
        CREATE TRIGGER identity_installation_guard BEFORE UPDATE OR DELETE ON identity_installation
        FOR EACH ROW EXECUTE FUNCTION identity_installation_guard()
    """)
    op.execute("""
        CREATE TABLE identity_account (
            id uuid PRIMARY KEY,
            login varchar(64) COLLATE "C" NOT NULL UNIQUE
                CHECK (login ~ '^[a-z0-9][a-z0-9._-]{1,62}[a-z0-9]$'),
            platform_role text NOT NULL CHECK (platform_role IN ('admin', 'user')),
            active boolean NOT NULL DEFAULT true,
            auth_epoch bigint NOT NULL DEFAULT 0 CHECK (auth_epoch >= 0),
            created_at timestamptz NOT NULL DEFAULT clock_timestamp()
        )
    """)
    op.execute("""
        CREATE FUNCTION identity_account_guard() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'DELETE' OR OLD.id <> NEW.id OR OLD.login <> NEW.login THEN
                RAISE EXCEPTION 'identity accounts and login keys are not recyclable';
            END IF;
            IF OLD.active <> NEW.active OR OLD.platform_role <> NEW.platform_role THEN
                NEW.auth_epoch := OLD.auth_epoch + 1;
            ELSIF NEW.auth_epoch < OLD.auth_epoch THEN
                RAISE EXCEPTION 'identity epoch cannot go backwards';
            END IF;
            RETURN NEW;
        END
        $$
    """)
    op.execute("""
        CREATE TRIGGER identity_account_guard BEFORE UPDATE OR DELETE ON identity_account
        FOR EACH ROW EXECUTE FUNCTION identity_account_guard()
    """)
    op.execute("""
        CREATE TABLE identity_credential (
            account_id uuid PRIMARY KEY REFERENCES identity_account(id),
            phc varchar(160) NOT NULL,
            issued_at timestamptz NOT NULL DEFAULT clock_timestamp()
        )
    """)
    # Account is the short, ordered current-authority fence for all credential writes.
    op.execute("""
        CREATE FUNCTION identity_credential_epoch() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            UPDATE identity_account SET auth_epoch = auth_epoch + 1
            WHERE id IN (OLD.account_id, NEW.account_id);
            RETURN NULL;
        END
        $$
    """)
    op.execute("""
        CREATE TRIGGER identity_credential_epoch AFTER UPDATE OR DELETE ON identity_credential
        FOR EACH ROW EXECUTE FUNCTION identity_credential_epoch()
    """)
    op.execute("""
        CREATE TABLE identity_team (
            id uuid PRIMARY KEY,
            name varchar(128) NOT NULL CHECK (length(name) > 0),
            active boolean NOT NULL DEFAULT true
        )
    """)
    op.execute("""
        CREATE TABLE identity_membership (
            team_id uuid NOT NULL REFERENCES identity_team(id),
            account_id uuid NOT NULL REFERENCES identity_account(id),
            PRIMARY KEY (team_id, account_id)
        )
    """)
    op.execute("CREATE INDEX identity_membership_account ON identity_membership(account_id)")
    op.execute("""
        CREATE TABLE identity_bootstrap (
            singleton boolean PRIMARY KEY REFERENCES identity_installation(singleton) CHECK (singleton),
            arm_id uuid NOT NULL UNIQUE,
            proof_digest bytea NOT NULL UNIQUE CHECK (octet_length(proof_digest) = 32),
            armed_at timestamptz NOT NULL,
            expires_at timestamptz NOT NULL CHECK (expires_at > armed_at)
        )
    """)
    op.execute("""
        CREATE TABLE identity_session (
            digest bytea PRIMARY KEY CHECK (octet_length(digest) = 32),
            account_id uuid NOT NULL REFERENCES identity_account(id),
            auth_epoch bigint NOT NULL,
            csrf varchar(43) NOT NULL CHECK (length(csrf) = 43),
            idle_until timestamptz NOT NULL,
            absolute_until timestamptz NOT NULL,
            fresh_until timestamptz NOT NULL,
            CHECK (idle_until <= absolute_until AND fresh_until <= absolute_until)
        )
    """)
    op.execute("CREATE INDEX identity_session_idle ON identity_session(idle_until)")
    op.execute("CREATE INDEX identity_session_account ON identity_session(account_id)")
    op.execute("""
        CREATE FUNCTION identity_revoke_changed_authority() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            DELETE FROM identity_session WHERE account_id = NEW.id;
            RETURN NULL;
        END
        $$
    """)
    op.execute("""
        CREATE TRIGGER identity_revoke_changed_authority AFTER UPDATE ON identity_account
        FOR EACH ROW WHEN (OLD.auth_epoch IS DISTINCT FROM NEW.auth_epoch)
        EXECUTE FUNCTION identity_revoke_changed_authority()
    """)
    op.execute("""
        CREATE TABLE identity_audit (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            operation_id uuid UNIQUE,
            installation_id uuid NOT NULL REFERENCES identity_installation(id),
            actor_class text NOT NULL CHECK (actor_class IN ('operator', 'account', 'proof')),
            actor_id uuid REFERENCES identity_account(id),
            operator_uid bigint,
            action text NOT NULL CHECK (action IN ('arm', 'setup', 'login', 'logout', 'reauthenticate')),
            reason text NOT NULL CHECK (reason IN ('initial-setup', 'replace-proof', 'proof-redeemed',
                                                  'password-verified', 'user-request')),
            outcome text NOT NULL CHECK (outcome = 'committed'),
            occurred_at timestamptz NOT NULL DEFAULT clock_timestamp()
        )
    """)
    op.execute("CREATE INDEX identity_audit_time ON identity_audit(occurred_at)")
    op.execute("""
        CREATE TABLE identity_limit_lane (lane text PRIMARY KEY, CHECK (lane IN ('login', 'setup', 'fresh')))
    """)
    op.execute("INSERT INTO identity_limit_lane VALUES ('login'), ('setup'), ('fresh')")
    op.execute("""
        CREATE TABLE identity_pressure (
            lane text NOT NULL REFERENCES identity_limit_lane(lane),
            axis text NOT NULL CHECK (axis IN ('global', 'source', 'pair', 'login')),
            key bytea NOT NULL CHECK (octet_length(key) IN (0, 32)),
            credit double precision NOT NULL CHECK (credit >= 0),
            touched timestamptz NOT NULL,
            PRIMARY KEY (lane, axis, key)
        )
    """)
    op.execute("CREATE INDEX identity_pressure_expiry ON identity_pressure(lane, touched)")


def downgrade():
    raise NotImplementedError("identity initialization cannot be reversed by a schema downgrade")
