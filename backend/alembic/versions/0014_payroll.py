"""Private payroll components attached to a single net receipt."""
from alembic import op
import sqlalchemy as sa

revision = "0014"
down_revision = "0013"


def upgrade():
    op.create_table("payroll_component",
        sa.Column("event_id", sa.String, sa.ForeignKey("cash_event.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("label", sa.String, primary_key=True),
        sa.Column("instrument_id", sa.String, sa.ForeignKey("instrument.id", ondelete="CASCADE"), nullable=False),
        sa.Column("digest", sa.String, nullable=False),
        sa.Column("approval_hash", sa.String, nullable=False),
        sa.Column("amount_paise", sa.BigInteger, nullable=False))
    op.create_index("ix_payroll_digest", "payroll_component", ["digest"])


def downgrade():
    op.drop_table("payroll_component")
