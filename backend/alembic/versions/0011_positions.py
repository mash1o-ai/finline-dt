"""Dated, owner-scoped holdings through the linked inventory instrument."""
from alembic import op
import sqlalchemy as sa

revision = "0011"
down_revision = "0010"


def upgrade():
    op.create_table("holding_snapshot",
        sa.Column("instrument_id", sa.String, sa.ForeignKey("instrument.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("observed_on", sa.String, primary_key=True),
        sa.Column("isin", sa.String(12), nullable=False),
        sa.Column("units", sa.String, nullable=False),
        sa.Column("amount_paise", sa.BigInteger, nullable=False))


def downgrade():
    op.drop_table("holding_snapshot")
