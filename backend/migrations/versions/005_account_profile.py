"""S03.1 checkpoint 1: profile metadata, without touching identity authority."""

from alembic import op

revision = "s031_profile"
down_revision = "s023_entry"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE identity_profile (
            account_id uuid PRIMARY KEY REFERENCES identity_account(id),
            display_name varchar(80) NOT NULL,
            contact_email varchar(254),
            avatar_icon text NOT NULL CHECK (avatar_icon IN ('initials', 'person', 'star', 'book', 'leaf')),
            avatar_color text NOT NULL CHECK (avatar_color IN ('blue', 'teal', 'violet', 'amber')),
            CHECK (contact_email IS NULL OR length(contact_email) > 0)
        )
    """)


def downgrade():
    raise NotImplementedError("profile data must not be discarded by downgrade")
