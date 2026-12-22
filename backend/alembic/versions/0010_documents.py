"""Private instrument attachments and reviewed balance imports."""
from alembic import op
import sqlalchemy as sa

revision = "0010"
down_revision = "0009"


def upgrade():
    op.create_table(
        "instrument_document",
        sa.Column("id", sa.String, primary_key=True),
        sa.Column("instrument_id", sa.String, sa.ForeignKey("instrument.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String, nullable=False),
        sa.Column("kind", sa.String, nullable=False),
        sa.Column("digest", sa.String, nullable=False),
        sa.Column("uploaded_at", sa.String, nullable=False),
        sa.Column("content", sa.LargeBinary, nullable=False),
        sa.Column("fields", sa.Text, nullable=False),
        sa.Column("state", sa.String, nullable=False),
        sa.Column("history", sa.Text, nullable=False, server_default="[]"),
        sa.Column("decision", sa.Text),
        sa.UniqueConstraint("instrument_id", "digest"),
    )


def downgrade():
    op.drop_table("instrument_document")
