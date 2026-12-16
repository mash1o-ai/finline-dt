"""Add recurring commitments, reminder dismissals and income assignments."""

from alembic import op
import sqlalchemy as sa

revision = "0004"
down_revision = "0003"


def upgrade():
    op.create_table(
        "commitment",
        sa.Column("id", sa.String, primary_key=True),
        sa.Column("instrument_id", sa.String, sa.ForeignKey("instrument.id"), nullable=False, index=True),
        sa.Column("label", sa.String(80), nullable=False),
        sa.Column("kind", sa.String, nullable=False),
        sa.Column("frequency", sa.String, nullable=False),
        sa.Column("starts_on", sa.Date, nullable=False),
        sa.Column("generated_through", sa.Date),
        sa.Column("gross_paise", sa.BigInteger),
        sa.Column("credit_paise", sa.BigInteger, nullable=False),
        sa.Column("certainty", sa.String, nullable=False),
        sa.Column("closed_on", sa.Date),
        sa.CheckConstraint("frequency IN ('weekly', 'monthly', 'yearly')"),
    )
    op.execute("ALTER TABLE cash_event ADD COLUMN commitment_id VARCHAR REFERENCES commitment(id)")
    op.add_column("cash_event", sa.Column("scheduled_on", sa.Date))
    op.add_column("cash_event", sa.Column("cancelled_at", sa.Integer))
    op.add_column("cash_event", sa.Column("certainty", sa.String, nullable=False, server_default="estimated"))
    op.add_column("cash_event", sa.Column("allocation_priority", sa.Integer, nullable=False, server_default="100"))
    op.create_index("uq_occurrence_slot", "cash_event", ["commitment_id", "scheduled_on"], unique=True)
    op.create_table(
        "reminder_dismissal",
        sa.Column("event_id", sa.String, sa.ForeignKey("cash_event.id"), primary_key=True),
        sa.Column("due_on", sa.Date, primary_key=True),
    )
    op.create_table(
        "income_assignment",
        sa.Column("bill_id", sa.String, sa.ForeignKey("cash_event.id"), primary_key=True),
        sa.Column("income_id", sa.String, sa.ForeignKey("cash_event.id"), primary_key=True, index=True),
        sa.Column("requested_paise", sa.BigInteger, nullable=False),
        sa.CheckConstraint("requested_paise > 0 AND bill_id <> income_id"),
    )


def downgrade():
    op.drop_table("income_assignment")
    op.drop_table("reminder_dismissal")
    op.drop_index("uq_occurrence_slot", table_name="cash_event")
    for column in ("allocation_priority", "certainty", "cancelled_at", "scheduled_on", "commitment_id"):
        op.drop_column("cash_event", column)
    op.drop_table("commitment")
