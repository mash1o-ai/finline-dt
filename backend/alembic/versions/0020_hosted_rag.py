"""Persist hosted settings and locally indexed document vectors."""
import json

from alembic import op
import sqlalchemy as sa

try:
    from app.local_vectors import vectors
except ModuleNotFoundError:
    from backend.app.local_vectors import vectors

revision = "0020"
down_revision = "0019"


def upgrade():
    op.create_table(
        "hosted_model",
        sa.Column("owner_id", sa.String, sa.ForeignKey("account.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("provider", sa.String, nullable=False),
        sa.Column("model", sa.String, nullable=False),
        sa.Column("credential", sa.LargeBinary, nullable=False),
    )
    op.add_column("document_passage", sa.Column("vectors", sa.Text, nullable=False, server_default="[]"))
    db = op.get_bind()
    pages = sa.table("document_passage", sa.column("document_id"), sa.column("page"),
                     sa.column("sections"), sa.column("vectors"))
    for key, page, sections in db.execute(sa.select(pages.c.document_id, pages.c.page, pages.c.sections)):
        db.execute(pages.update().where(pages.c.document_id == key, pages.c.page == page)
                   .values(vectors=json.dumps(vectors(json.loads(sections)))))


def downgrade():
    op.drop_column("document_passage", "vectors")
    op.drop_table("hosted_model")
