"""Account-owned demo profiles and last one-time decision."""
from alembic import op
import sqlalchemy as sa

revision = "0012"
down_revision = "0011"


def upgrade():
    op.create_table("model_profile",
        sa.Column("id", sa.String, primary_key=True),
        sa.Column("owner_id", sa.String, sa.ForeignKey("account.id", ondelete="CASCADE"), nullable=False),
        sa.Column("model", sa.String, nullable=False),
        sa.Column("status", sa.String, nullable=False),
        sa.UniqueConstraint("owner_id", "model"))
    op.create_table("model_consent",
        sa.Column("profile_id", sa.String, sa.ForeignKey("model_profile.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("decision", sa.String, nullable=False),
        sa.Column("scope", sa.String),
        sa.Column("resource_id", sa.String),
        sa.Column("decided_at", sa.BigInteger, nullable=False))


def downgrade():
    op.drop_table("model_consent")
    op.drop_table("model_profile")
