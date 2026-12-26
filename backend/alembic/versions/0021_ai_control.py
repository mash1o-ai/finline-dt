"""Owner processing mode and at most one outstanding disclosure per owner."""
from alembic import op
import sqlalchemy as sa

revision = "0021"
down_revision = "0020"


def upgrade():
    op.create_table("ai_control",
        sa.Column("owner_id", sa.String, sa.ForeignKey("account.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("mode", sa.String, nullable=False),
        sa.Column("version", sa.String, nullable=False),
        sa.Column("pending", sa.String),
        sa.Column("expires", sa.BigInteger))


def downgrade():
    op.drop_table("ai_control")
