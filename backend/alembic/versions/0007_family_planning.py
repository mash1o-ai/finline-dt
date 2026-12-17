"""Add canonical family records, member links and funding declarations."""

from alembic import op

revision = "0007"
down_revision = "0006"


def upgrade():
    op.execute("""
        CREATE TABLE family_plan_record (
            id TEXT PRIMARY KEY NOT NULL,
            family_id TEXT NOT NULL REFERENCES family(id),
            kind TEXT NOT NULL CHECK (kind IN ('asset','account','liability','bill','goal')),
            label TEXT NOT NULL,
            amount_paise INTEGER CHECK (amount_paise >= 0),
            observed_on DATE,
            due_on DATE,
            payer_id TEXT REFERENCES account(id),
            joint_record_id TEXT REFERENCES family_plan_record(id),
            paid_paise INTEGER NOT NULL DEFAULT 0 CHECK (paid_paise >= 0),
            revision INTEGER NOT NULL DEFAULT 1
        )
    """)
    op.create_index("ix_family_plan_record_family", "family_plan_record", ["family_id"])
    op.create_index("uq_family_plan_joint_due", "family_plan_record", ["joint_record_id", "due_on"], unique=True)
    op.execute("""
        CREATE TABLE family_plan_interest (
            record_id TEXT NOT NULL REFERENCES family_plan_record(id),
            account_id TEXT NOT NULL REFERENCES account(id),
            share_bps INTEGER NOT NULL CHECK (share_bps BETWEEN 0 AND 10000),
            can_edit INTEGER NOT NULL CHECK (can_edit IN (0, 1)),
            PRIMARY KEY (record_id, account_id)
        )
    """)
    op.execute("""
        CREATE TABLE family_plan_link (
            family_id TEXT NOT NULL REFERENCES family(id),
            record_id TEXT NOT NULL REFERENCES family_plan_record(id),
            instrument_id TEXT NOT NULL REFERENCES instrument(id),
            PRIMARY KEY (family_id, instrument_id)
        )
    """)
    op.create_index("ix_family_plan_link_record", "family_plan_link", ["record_id"])
    op.execute("""
        CREATE TABLE family_plan_contribution (
            record_id TEXT NOT NULL REFERENCES family_plan_record(id),
            account_id TEXT NOT NULL REFERENCES account(id),
            id TEXT NOT NULL,
            pledged_on DATE NOT NULL,
            received_on DATE,
            amount_paise INTEGER NOT NULL CHECK (amount_paise > 0),
            status TEXT NOT NULL CHECK (status IN ('pledged', 'received', 'withdrawn')),
            PRIMARY KEY (record_id, account_id, id)
        )
    """)
    op.execute("""
        CREATE TABLE family_plan_history (
            id INTEGER PRIMARY KEY,
            record_id TEXT NOT NULL REFERENCES family_plan_record(id),
            actor_id TEXT NOT NULL REFERENCES account(id),
            changed_at INTEGER NOT NULL,
            action TEXT NOT NULL,
            details TEXT NOT NULL
        )
    """)
    op.create_index("ix_family_plan_history_record", "family_plan_history", ["record_id"])


def downgrade():
    for table in ("history", "contribution", "link", "interest", "record"):
        op.drop_table("family_plan_" + table)
