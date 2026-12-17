"""Add optional manually recorded instrument terms."""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"

COLUMNS = (
    ("credit_limit_paise", sa.BigInteger),
    ("minimum_due_paise", sa.BigInteger),
    ("rate_type", sa.String),
    ("next_reset_on", sa.Date),
    ("matures_on", sa.Date),
    ("cost_basis_paise", sa.BigInteger),
)


def upgrade():
    for name, kind in COLUMNS:
        op.add_column("instrument", sa.Column(name, kind))


def downgrade():
    for name, _ in reversed(COLUMNS):
        op.drop_column("instrument", name)
