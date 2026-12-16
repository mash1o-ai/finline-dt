"""Add private instruments, dated cash activity and family visibility."""

from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"


def upgrade():
    op.create_table(
        "instrument",
        sa.Column("id", sa.String, primary_key=True),
        sa.Column("owner_id", sa.String, sa.ForeignKey("account.id"), nullable=False, index=True),
        sa.Column("label", sa.String(80), nullable=False),
        sa.Column("category", sa.String, nullable=False),
        sa.Column("kind", sa.String(80), nullable=False),
        sa.Column("notes", sa.String(2000), nullable=False),
        sa.Column("related_id", sa.String, sa.ForeignKey("instrument.id")),
        sa.Column("target_paise", sa.BigInteger),
        sa.Column("target_date", sa.Date),
        sa.Column("archived", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("revision", sa.Integer, nullable=False, server_default="1"),
    )
    op.create_table(
        "valuation",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("instrument_id", sa.String, sa.ForeignKey("instrument.id"), nullable=False),
        sa.Column("observed_on", sa.Date, nullable=False),
        sa.Column("amount_paise", sa.BigInteger),
    )
    op.create_index("ix_valuation_date", "valuation", ["instrument_id", "observed_on", "id"])
    op.create_table(
        "cash_event",
        sa.Column("id", sa.String, primary_key=True),
        sa.Column("instrument_id", sa.String, sa.ForeignKey("instrument.id"), nullable=False, index=True),
        sa.Column("label", sa.String(80), nullable=False),
        sa.Column("kind", sa.String, nullable=False),
        sa.Column("due_on", sa.Date),
        sa.Column("gross_paise", sa.BigInteger),
        sa.Column("credit_paise", sa.BigInteger, nullable=False),
        sa.Column("revision", sa.Integer, nullable=False, server_default="1"),
        sa.CheckConstraint("credit_paise >= 0 AND (gross_paise >= credit_paise OR (gross_paise IS NULL AND credit_paise = 0))"),
    )
    op.create_table(
        "cash_settlement",
        sa.Column("id", sa.String, primary_key=True),
        sa.Column("event_id", sa.String, sa.ForeignKey("cash_event.id"), nullable=False, index=True),
        sa.Column("request_key", sa.String(80), nullable=False),
        sa.Column("settled_on", sa.Date, nullable=False),
        sa.Column("amount_paise", sa.BigInteger, nullable=False),
        sa.Column("interest_paise", sa.BigInteger),
        sa.Column("principal_paise", sa.BigInteger),
        sa.UniqueConstraint("event_id", "request_key"),
        sa.CheckConstraint("amount_paise > 0"),
    )
    op.create_table(
        "instrument_grant",
        sa.Column("family_id", sa.String, sa.ForeignKey("family.id"), primary_key=True),
        sa.Column("instrument_id", sa.String, sa.ForeignKey("instrument.id"), primary_key=True),
        sa.Column("membership_invitation_id", sa.String, sa.ForeignKey("family_invitation.id")),
        sa.Column("revoked_at", sa.Integer),
    )


def downgrade():
    for table in ("instrument_grant", "cash_settlement", "cash_event", "valuation", "instrument"):
        op.drop_table(table)
