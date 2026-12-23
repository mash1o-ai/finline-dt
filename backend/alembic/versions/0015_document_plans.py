"""Retain reviewed plans independently of the source file."""
from alembic import op
import sqlalchemy as sa

revision = "0015"
down_revision = "0014"


def upgrade():
    op.create_table("document_plan",
        sa.Column("instrument_id", sa.String, sa.ForeignKey("instrument.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("digest", sa.String, primary_key=True),
        sa.Column("document_id", sa.String, sa.ForeignKey("instrument_document.id", ondelete="SET NULL")),
        sa.Column("details", sa.Text, nullable=False),
        sa.Column("event_ids", sa.Text, nullable=False))


    op.create_table("card_offer",
        sa.Column("instrument_id", sa.String, sa.ForeignKey("instrument.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("name", sa.String, primary_key=True),
        sa.Column("details", sa.Text, nullable=False))

def downgrade():
    op.drop_table("card_offer")
    op.drop_table("document_plan")
