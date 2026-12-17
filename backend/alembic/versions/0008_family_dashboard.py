"""Add consent for shared balance history and local data control requests."""

from alembic import op
import sqlalchemy as sa

revision = "0008"
down_revision = "0007"


def upgrade():
    op.add_column("instrument_grant", sa.Column("include_history", sa.Boolean, nullable=False, server_default=sa.false()))
    op.create_table(
        "export_request",
        sa.Column("id", sa.String, primary_key=True),
        sa.Column("account_id", sa.String, sa.ForeignKey("account.id"), nullable=False, index=True),
        sa.Column("family_id", sa.String, sa.ForeignKey("family.id")),
        sa.Column("expires_at", sa.Integer, nullable=False),
    )
    op.create_index("ix_export_request_expiry", "export_request", ["expires_at"])
    op.create_table(
        "account_deletion_request",
        sa.Column("account_id", sa.String, sa.ForeignKey("account.id"), primary_key=True),
        sa.Column("requested_at", sa.Integer, nullable=False),
    )


def downgrade():
    op.drop_table("account_deletion_request")
    op.drop_table("export_request")
    op.drop_column("instrument_grant", "include_history")
