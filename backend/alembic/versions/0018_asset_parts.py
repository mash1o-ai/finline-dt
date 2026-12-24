"""Keep asset membership separate from settlement account references."""
import sqlalchemy as sa
from alembic import op

revision = "0018"
down_revision = "0017"


def upgrade():
    op.create_table("asset_part",
        sa.Column("part_id", sa.String, sa.ForeignKey("instrument.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("asset_id", sa.String, sa.ForeignKey("instrument.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.CheckConstraint("asset_id <> part_id"))
    op.execute("""INSERT INTO asset_part (part_id,asset_id)
        SELECT p.id,a.id FROM instrument p JOIN instrument a ON a.id=p.related_id AND p.owner_id=a.owner_id
        WHERE NOT a.archived AND NOT p.archived AND a.category IN ('asset','investment') AND p.category IN ('liability','bill','insurance')""")


def downgrade():
    op.drop_table("asset_part")
