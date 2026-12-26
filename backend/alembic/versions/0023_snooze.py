"""Suppress a reviewed revision for seven days."""
from alembic import op
import sqlalchemy as sa

revision = "0023"
down_revision = "0022"


def upgrade():
    op.create_table("finding_snooze",
        sa.Column("instrument_id", sa.String, sa.ForeignKey("instrument.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("revision", sa.String, nullable=False),
        sa.Column("until_day", sa.String, nullable=False))


def downgrade():
    op.drop_table("finding_snooze")
