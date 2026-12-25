"""Owner-only recovery versions for personal ledger resets."""
from alembic import op
import sqlalchemy as sa

revision = "0019"
down_revision = "0018"


def upgrade():
    op.create_table("finance_version",
        sa.Column("id", sa.String, primary_key=True),
        sa.Column("owner_id", sa.String, sa.ForeignKey("account.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("created", sa.BigInteger, nullable=False),
        sa.Column("expires", sa.BigInteger, nullable=False, index=True),
        sa.Column("records", sa.Integer, nullable=False),
        sa.Column("documents", sa.Integer, nullable=False),
        sa.Column("rules", sa.Integer, nullable=False))
    op.create_table("finance_version_row",
        sa.Column("version_id", sa.String, sa.ForeignKey("finance_version.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("ordinal", sa.Integer, primary_key=True),
        sa.Column("source_table", sa.String, nullable=False),
        sa.Column("fields", sa.Text, nullable=False),
        sa.Column("attachment", sa.LargeBinary))


def downgrade():
    op.drop_table("finance_version_row")
    op.drop_table("finance_version")
