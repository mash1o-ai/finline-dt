"""Add private calculation catalogs and lender revision history."""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"


def upgrade():
    op.add_column("cash_event", sa.Column("expected_interest_paise", sa.BigInteger))
    op.create_table(
        "calculation_rule",
        sa.Column("owner_id", sa.String, sa.ForeignKey("account.id"), primary_key=True),
        sa.Column("product", sa.String, primary_key=True),
        sa.Column("jurisdiction", sa.String, primary_key=True),
        sa.Column("version", sa.String, primary_key=True),
        sa.Column("starts_on", sa.Date, nullable=False),
        sa.Column("ends_before", sa.Date),
        sa.Column("terms", sa.Text, nullable=False),
    )
    op.create_table(
        "loan_schedule_revision",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("instrument_id", sa.String, sa.ForeignKey("instrument.id"), nullable=False, index=True),
        sa.Column("recorded_at", sa.Integer, nullable=False),
        sa.Column("request_key", sa.String(80)),
        sa.Column("status", sa.String, nullable=False),
        sa.Column("terms", sa.Text, nullable=False),
        sa.Column("previous_schedule", sa.Text, nullable=False),
        sa.UniqueConstraint("instrument_id", "request_key"),
    )


def downgrade():
    op.drop_table("loan_schedule_revision")
    op.drop_table("calculation_rule")
    op.drop_column("cash_event", "expected_interest_paise")
