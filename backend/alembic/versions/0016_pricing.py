"""Private confirmed listings and dated observations."""
import sqlalchemy as sa
from alembic import op

revision = "0016"
down_revision = "0015"


def upgrade():
    op.create_table("listing_binding",
        sa.Column("instrument_id", sa.String, sa.ForeignKey("instrument.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("binding", sa.String, nullable=False, unique=True),
        sa.Column("terms", sa.Text, nullable=False),
        sa.Column("valuation_id", sa.Integer),
        sa.Column("snapshot_day", sa.String),
        sa.Column("offline", sa.Boolean, nullable=False, server_default=sa.false()))
    op.create_table("quote_observation",
        sa.Column("instrument_id", sa.String, sa.ForeignKey("instrument.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("binding", sa.String, primary_key=True),
        sa.Column("observed", sa.BigInteger, primary_key=True),
        sa.Column("details", sa.Text, nullable=False),
        sa.Column("request_key", sa.String),
        sa.Column("payload", sa.Text),
        sa.UniqueConstraint("instrument_id", "request_key"))


def downgrade():
    op.drop_table("quote_observation")
    op.drop_table("listing_binding")
