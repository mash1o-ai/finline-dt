"""Private ticket threads with operator-only audit entries."""
import sqlalchemy as sa
from alembic import op

revision = "0017"
down_revision = "0016"


def upgrade():
    op.create_table("support_ticket",
        sa.Column("id", sa.String, primary_key=True),
        sa.Column("owner", sa.String, sa.ForeignKey("account.id", ondelete="CASCADE"), nullable=False),
        sa.Column("assigned", sa.String, sa.ForeignKey("account.id", ondelete="SET NULL")),
        sa.Column("category", sa.String, nullable=False),
        sa.Column("subject", sa.String, nullable=False),
        sa.Column("diagnostic", sa.Text),
        sa.Column("digest", sa.String, nullable=False),
        sa.Column("status", sa.String, nullable=False),
        sa.Column("priority", sa.String, nullable=False),
        sa.Column("revision", sa.Integer, nullable=False),
        sa.Column("unread", sa.Boolean, nullable=False),
        sa.Column("updated", sa.BigInteger, nullable=False))
    op.create_index("ix_ticket_owner","support_ticket",["owner"])
    op.create_table("ticket_event",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("ticket", sa.String, sa.ForeignKey("support_ticket.id",ondelete="CASCADE"),nullable=False,index=True),
        sa.Column("actor",sa.String,sa.ForeignKey("account.id",ondelete="SET NULL")),
        sa.Column("internal",sa.Boolean,nullable=False),
        sa.Column("details",sa.Text,nullable=False))


def downgrade():
    op.drop_table("ticket_event")
    op.drop_table("support_ticket")
