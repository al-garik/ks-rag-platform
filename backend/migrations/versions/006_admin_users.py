"""S03.1 checkpoint 2: extend existing identity audit for user administration."""

from alembic import op

revision = "s031_admin"
down_revision = "s031_profile"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        ALTER TABLE identity_audit DROP CONSTRAINT identity_audit_action_check,
            DROP CONSTRAINT identity_audit_reason_check,
            ADD CONSTRAINT identity_audit_action_check CHECK (action IN (
                'arm', 'setup', 'login', 'logout', 'reauthenticate', 'password-change', 'repair-admin',
                'invite-issue', 'invite-revoke', 'invite-redeem',
                'recovery-issue', 'recovery-revoke', 'recovery-redeem',
                'role-change', 'account-enable', 'account-disable', 'sessions-revoke')),
            ADD CONSTRAINT identity_audit_reason_check CHECK (reason IN (
                'initial-setup', 'replace-proof', 'proof-redeemed', 'password-verified', 'user-request',
                'invite-request', 'recovery-request', 'revoke-proof', 'credential-lost',
                'credential-compromised', 'no-eligible-admin', 'admin-request')),
            ADD CONSTRAINT identity_audit_admin_effect_check CHECK (
                action NOT IN ('role-change', 'account-enable', 'account-disable', 'sessions-revoke') OR (
                    actor_class = 'account' AND actor_id IS NOT NULL AND target_id IS NOT NULL AND reason = 'admin-request'
                    AND (action = 'role-change') = (assigned_role IS NOT NULL)
                )
            )
    """)
    op.execute("""
        CREATE INDEX identity_audit_user_detail ON identity_audit(installation_id, target_id, id DESC)
        WHERE action IN ('role-change', 'account-enable', 'account-disable', 'sessions-revoke')
    """)


def downgrade():
    raise NotImplementedError("account administration audit must not be discarded by downgrade")
