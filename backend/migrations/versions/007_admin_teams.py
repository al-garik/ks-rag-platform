"""S03.2: version team commands and extend the existing identity audit."""

from alembic import op

revision = "s032_teams"
down_revision = "s031_admin"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("ALTER TABLE identity_team ADD COLUMN version bigint NOT NULL DEFAULT 0 CHECK (version >= 0)")
    # AccountEntry already inserts into the same roster under the installation/team
    # fence. Its insert must also invalidate any previously observed team version.
    op.execute("""
        CREATE FUNCTION identity_bump_roster_version() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            UPDATE identity_team SET version = version + 1
            WHERE id = CASE WHEN TG_OP = 'INSERT' THEN NEW.team_id ELSE OLD.team_id END;
            RETURN NULL;
        END
        $$
    """)
    op.execute("""
        CREATE TRIGGER identity_roster_version AFTER INSERT OR DELETE ON identity_membership
        FOR EACH ROW EXECUTE FUNCTION identity_bump_roster_version()
    """)
    op.execute("""
        ALTER TABLE identity_audit DROP CONSTRAINT identity_audit_action_check,
            ADD CONSTRAINT identity_audit_action_check CHECK (action IN (
                'arm', 'setup', 'login', 'logout', 'reauthenticate', 'password-change', 'repair-admin',
                'invite-issue', 'invite-revoke', 'invite-redeem',
                'recovery-issue', 'recovery-revoke', 'recovery-redeem',
                'role-change', 'account-enable', 'account-disable', 'sessions-revoke',
                'team-create', 'team-rename', 'team-enable', 'team-disable', 'member-add', 'member-remove')),
            ADD CONSTRAINT identity_audit_team_effect_check CHECK (
                action NOT IN ('team-create', 'team-rename', 'team-enable', 'team-disable', 'member-add', 'member-remove') OR (
                    actor_class = 'account' AND actor_id IS NOT NULL AND team_id IS NOT NULL AND reason = 'admin-request'
                    AND (action IN ('member-add', 'member-remove')) = (target_id IS NOT NULL)
                    AND assigned_role IS NULL AND proof_id IS NULL AND bound_login IS NULL
                )
            )
    """)
    op.execute("""
        CREATE INDEX identity_audit_team_detail ON identity_audit(installation_id, team_id, id DESC)
        WHERE action IN ('team-create', 'team-rename', 'team-enable', 'team-disable', 'member-add', 'member-remove')
    """)


def downgrade():
    raise NotImplementedError("team administration audit must not be discarded by downgrade")
