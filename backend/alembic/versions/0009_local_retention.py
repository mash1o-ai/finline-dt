"""Track audit expiry and non-authenticating former-member identities."""

from datetime import UTC, datetime
import json

from alembic import op
import sqlalchemy as sa

revision = "0009"
down_revision = "0008"


def upgrade():
    op.create_table(
        "former_member",
        sa.Column("account_id", sa.String, sa.ForeignKey("account.id"), primary_key=True),
    )
    op.add_column("family_plan_history", sa.Column("purge_after", sa.Integer))
    op.create_index("ix_family_plan_history_expiry", "family_plan_history", ["purge_after"])

    for table in ("family_balance_day", "family_payment_day"):
        op.create_table(
            table,
            sa.Column("record_id", sa.String, sa.ForeignKey("family_plan_record.id"), primary_key=True),
            sa.Column("day", sa.Date, primary_key=True),
            sa.Column("amount_paise", sa.BigInteger, nullable=False),
        )
    connection = op.get_bind()
    rows = connection.exec_driver_sql(
        "SELECT record_id, changed_at, action, details FROM family_plan_history "
        "WHERE action IN ('created','updated','payment_recorded') ORDER BY id",
    ).mappings().all()
    for row in rows:
        data = json.loads(row["details"])
        if row["action"] == "payment_recorded":
            day = datetime.fromtimestamp(row["changed_at"], UTC).date().isoformat()
            connection.exec_driver_sql(
                "INSERT INTO family_payment_day VALUES (?, ?, ?) ON CONFLICT(record_id, day) "
                "DO UPDATE SET amount_paise = family_payment_day.amount_paise + excluded.amount_paise",
                (row["record_id"], day, data["amount_paise"]),
            )
        else:
            observation = data["after"] if row["action"] == "updated" else data
            if observation["observed_on"] is not None and observation["amount_paise"] is not None:
                connection.exec_driver_sql(
                    "INSERT INTO family_balance_day VALUES (?, ?, ?) ON CONFLICT(record_id, day) "
                    "DO UPDATE SET amount_paise = excluded.amount_paise",
                    (row["record_id"], observation["observed_on"], observation["amount_paise"]),
                )


def downgrade():
    op.drop_table("family_payment_day")
    op.drop_table("family_balance_day")
    op.drop_index("ix_family_plan_history_expiry", table_name="family_plan_history")
    op.drop_column("family_plan_history", "purge_after")
    op.drop_table("former_member")
