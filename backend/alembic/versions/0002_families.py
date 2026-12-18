"""Add local families, invitations and memberships."""

from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"


def upgrade():
    op.create_table(
        "family",
        sa.Column("id", sa.String, primary_key=True),
        sa.Column("name", sa.String(80), nullable=False),
    )
    op.create_table(
        "family_invitation",
        sa.Column("id", sa.String, primary_key=True),
        sa.Column("family_id", sa.String, sa.ForeignKey("family.id"), nullable=False),
        sa.Column("recipient_id", sa.String, sa.ForeignKey("account.id"), nullable=False),
        sa.Column("expires_at", sa.Integer, nullable=False),
        sa.Column("accepted_at", sa.Integer),
        sa.Column("revoked_at", sa.Integer),
        sa.CheckConstraint("accepted_at IS NULL OR revoked_at IS NULL"),
    )
    op.create_index(
        "uq_family_pending_invitation", "family_invitation", ["family_id", "recipient_id"],
        unique=True, sqlite_where=sa.text("accepted_at IS NULL AND revoked_at IS NULL"),
        postgresql_where=sa.text("accepted_at IS NULL AND revoked_at IS NULL"),
    )
    op.create_index("ix_family_invitation_recipient", "family_invitation", ["recipient_id"])
    op.create_table(
        "family_membership",
        sa.Column("family_id", sa.String, sa.ForeignKey("family.id"), primary_key=True),
        sa.Column("account_id", sa.String, sa.ForeignKey("account.id"), primary_key=True),
        sa.Column("role", sa.String, nullable=False),
        sa.Column("joined_at", sa.Integer, nullable=False),
        sa.Column("departed_at", sa.Integer),
        sa.Column("invitation_id", sa.String, sa.ForeignKey("family_invitation.id")),
        sa.CheckConstraint("role IN ('admin', 'member')"),
    )
    op.create_index(
        "uq_family_active_admin", "family_membership", ["family_id"],
        unique=True, sqlite_where=sa.text("role = 'admin' AND departed_at IS NULL"),
        postgresql_where=sa.text("role = 'admin' AND departed_at IS NULL"),
    )
    op.create_index("ix_family_membership_account", "family_membership", ["account_id"])


def downgrade():
    op.drop_table("family_membership")
    op.drop_table("family_invitation")
    op.drop_table("family")
