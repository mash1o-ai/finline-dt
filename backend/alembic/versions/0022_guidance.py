"""Origin of reviewed bank rows and confirmed entry batches."""
from alembic import op
import sqlalchemy as sa

revision = "0022"
down_revision = "0021"


def upgrade():
    op.create_table("bank_credit",
        sa.Column("fingerprint", sa.String, primary_key=True),
        sa.Column("account_id", sa.String, sa.ForeignKey("instrument.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_id", sa.String, sa.ForeignKey("cash_event.id", ondelete="CASCADE"), unique=True),
        sa.Column("digest", sa.String, nullable=False),
        sa.Column("source_row", sa.Integer, nullable=False),
        sa.Column("details", sa.Text, nullable=False))
    op.create_table("entry_batch",
        sa.Column("request_id", sa.String, primary_key=True),
        sa.Column("instrument_id", sa.String, sa.ForeignKey("instrument.id", ondelete="CASCADE"), nullable=False),
        sa.Column("approval", sa.String, nullable=False))


def downgrade():
    op.drop_table("entry_batch")
    op.drop_table("bank_credit")
