"""Private page index and profile access generation."""
from alembic import op
import sqlalchemy as sa

revision = "0013"
down_revision = "0012"


def upgrade():
    op.add_column("model_profile", sa.Column("access_version", sa.Integer, nullable=False, server_default="0"))
    op.add_column("instrument_document", sa.Column("index_revision", sa.String))
    op.add_column("instrument_document", sa.Column("unreadable_pages", sa.Text, nullable=False, server_default="[]"))
    op.create_table("document_passage",
        sa.Column("document_id", sa.String, sa.ForeignKey("instrument_document.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("page", sa.Integer, primary_key=True),
        sa.Column("sections", sa.Text, nullable=False))


def downgrade():
    op.drop_table("document_passage")
    op.drop_column("instrument_document", "unreadable_pages")
    op.drop_column("instrument_document", "index_revision")
    op.drop_column("model_profile", "access_version")
