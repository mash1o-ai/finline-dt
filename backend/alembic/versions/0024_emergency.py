"""Private verification records and separate, revocable text grants."""
import sqlalchemy as sa
from alembic import op

revision = "0024"
down_revision = "0023"


def upgrade():
    op.create_table("emergency_check",
        sa.Column("instrument_id", sa.String, sa.ForeignKey("instrument.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("nominee", sa.Integer, nullable=False),
        sa.Column("instruction", sa.Text, nullable=False),
        sa.Column("verified", sa.String, nullable=False))
    op.create_table("instruction_grant",
        sa.Column("instrument_id", sa.String, sa.ForeignKey("emergency_check.instrument_id", ondelete="CASCADE"), primary_key=True),
        sa.Column("recipient", sa.String, sa.ForeignKey("account.id", ondelete="CASCADE"), nullable=False))


def downgrade():
    op.drop_table("instruction_grant")
    op.drop_table("emergency_check")
