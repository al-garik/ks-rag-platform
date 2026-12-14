"""Establish the control-plane revision without creating domain tables."""

revision = "s012_base"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    raise NotImplementedError
