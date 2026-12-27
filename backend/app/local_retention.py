"""Local-only account erasure and managed SQLite backup retention."""

import hashlib
import json
import os
import re
import sqlite3
import tempfile
from contextlib import closing, contextmanager
from fcntl import LOCK_EX, LOCK_NB, LOCK_SH, flock
from pathlib import Path
from uuid import uuid4

from .family_planning import end_planning_membership
from .storage import engine_for, migrate

DAY = 86400
BACKUP_LIFETIME = 30 * DAY
AUDIT_LIFETIME = 90 * DAY
BACKUP_NAME = re.compile(r"backup-(\d+)-[a-f0-9]{32}\.sqlite")


class AdministratorTransferRequired(Exception):
    pass


def retention_directory(path):
    path = Path(path).resolve()
    return path.with_name(path.name + ".retention")


@contextmanager
def database_lock(path, *, exclusive=False):
    directory = retention_directory(path)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (directory / "instance.lock").open("a") as lock:
        flock(lock, (LOCK_EX if exclusive else LOCK_SH) | LOCK_NB)
        yield


def deletion_key(account_id):
    return hashlib.sha256(account_id.encode()).hexdigest()


def journal_path(path):
    return retention_directory(path) / "deletions.sqlite"


def initialize_journal(path):
    file = journal_path(path)
    file.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not file.exists() and any(file.parent.glob("backup-*.sqlite")):
        raise ValueError("Managed backups exist without their deletion ledger")
    # Creation is idempotent. The directory is private and survives restoration of the active database.
    descriptor = os.open(file, os.O_CREAT | os.O_RDWR, 0o600)
    os.close(descriptor)
    with closing(sqlite3.connect(file)) as ledger, ledger:
        ledger.execute(
            "CREATE TABLE IF NOT EXISTS deletion (account_key TEXT PRIMARY KEY, former_id TEXT NOT NULL, "
            "deleted_at INTEGER NOT NULL, administrators TEXT NOT NULL)"
        )
    return file


def clear_personal_finances(connection, actor):
    """Remove only this owner's financial ledger in the caller's write transaction."""
    instruments = "SELECT id FROM instrument WHERE owner_id = ?"
    events = "SELECT id FROM cash_event WHERE instrument_id IN (" + instruments + ")"
    for table, column in (("reminder_dismissal", "event_id"), ("cash_settlement", "event_id")):
        connection.exec_driver_sql(f"DELETE FROM {table} WHERE {column} IN ({events})", (actor,))
    connection.exec_driver_sql(
        f"DELETE FROM income_assignment WHERE bill_id IN ({events}) OR income_id IN ({events})", (actor, actor),
    )
    for table, column in (("holding_snapshot", "instrument_id"), ("instrument_document", "instrument_id"), ("cash_event", "instrument_id"), ("commitment", "instrument_id"),
                          ("family_plan_link", "instrument_id"), ("loan_schedule_revision", "instrument_id"),
                          ("valuation", "instrument_id"), ("instrument_grant", "instrument_id")):
        connection.exec_driver_sql(f"DELETE FROM {table} WHERE {column} IN ({instruments})", (actor,))
    connection.exec_driver_sql(f"UPDATE instrument SET related_id = NULL WHERE related_id IN ({instruments})", (actor,))
    connection.exec_driver_sql("DELETE FROM instruction_grant WHERE recipient = ?", (actor,))
    connection.exec_driver_sql("DELETE FROM instrument WHERE owner_id = ?", (actor,))
    connection.exec_driver_sql("DELETE FROM calculation_rule WHERE owner_id = ?", (actor,))


def purge_personal_data(connection, account, former_id, deleted_at, administrators):
    actor = account["id"]
    active = connection.exec_driver_sql(
        "SELECT family_id, role FROM family_membership WHERE account_id = ? AND departed_at IS NULL", (actor,),
    ).all()
    # The placeholder is never accepted by the login query and carries no personal credentials or username.
    connection.exec_driver_sql("INSERT INTO account VALUES (?, ?, '')", (former_id, former_id))
    connection.exec_driver_sql("INSERT INTO former_member VALUES (?)", (former_id,))
    for member in active:
        if member.role == "admin":
            # Replay only the explicit transfer captured in the deletion ledger.
            successor = administrators.get(member.family_id)
            connection.exec_driver_sql(
                "UPDATE family_membership SET role = 'member' WHERE family_id = ? AND account_id = ?",
                (member.family_id, actor),
            )
            if not successor or not connection.exec_driver_sql(
                "SELECT 1 FROM account WHERE id=? AND id NOT IN (SELECT account_id FROM former_member)",
                (successor,)).first():
                raise ValueError("Missing verified administrator in restored snapshot")
            connection.exec_driver_sql(
                "INSERT INTO family_membership(family_id,account_id,role,joined_at) VALUES (?,?,'admin',?) "
                "ON CONFLICT(family_id,account_id) DO UPDATE SET role='admin', departed_at=NULL",
                (member.family_id, successor, deleted_at),
            )
        end_planning_membership(connection, member.family_id, actor, former_id, lambda: deleted_at)

    for table in ("family_plan_interest", "family_plan_contribution"):
        connection.exec_driver_sql(f"UPDATE {table} SET account_id = ? WHERE account_id = ?", (former_id, actor))
    pg = connection.dialect.name == "postgresql"
    contains = "strpos" if pg else "instr"
    earliest = "least" if pg else "min"
    for row in connection.exec_driver_sql(
        f"SELECT id, actor_id, details FROM family_plan_history WHERE actor_id = ? OR {contains}(details, ?) > 0",
        (actor, actor),
    ).mappings().all():
        # Audit payloads use structured account IDs, including payer fields in earlier revisions.
        details = row["details"].replace(json.dumps(actor), json.dumps(former_id))
        connection.exec_driver_sql(
            "UPDATE family_plan_history SET actor_id = ?, details = ?, "
            f"purge_after = {earliest}(coalesce(purge_after, ?), ?) WHERE id = ?",
            (former_id if row["actor_id"] == actor else row["actor_id"], details,
             deleted_at + AUDIT_LIFETIME, deleted_at + AUDIT_LIFETIME, row["id"]),
        )
    # A departure event can be attributed to the placeholder before its account appears in the payload.
    connection.exec_driver_sql(
        "UPDATE family_plan_history SET purge_after = coalesce(purge_after, ?) WHERE actor_id = ?",
        (deleted_at + AUDIT_LIFETIME, former_id),
    )

    clear_personal_finances(connection, actor)
    for table in ("session", "export_request", "account_deletion_request", "family_membership"):
        connection.exec_driver_sql(f"DELETE FROM {table} WHERE account_id = ?", (actor,))
    connection.exec_driver_sql(
        "UPDATE family_membership SET invitation_id = NULL WHERE invitation_id IN "
        "(SELECT id FROM family_invitation WHERE recipient_id = ?)", (actor,),
    )
    connection.exec_driver_sql("DELETE FROM family_invitation WHERE recipient_id = ?", (actor,))
    connection.exec_driver_sql(
        "DELETE FROM login_attempt WHERE key IN (?, ?)", (deletion_key(account["username"]), "reauth:" + actor),
    )
    connection.exec_driver_sql("DELETE FROM account WHERE id = ?", (actor,))


def erase_local_account(path, account_id, now):
    """Commit the live purge and independent restore ledger through SQLite's rollback journals."""
    ledger = initialize_journal(path)
    engine = engine_for(path)
    try:
        with engine.connect() as connection:
            connection.exec_driver_sql("ATTACH DATABASE ? AS retention", (str(ledger),))
            for schema in ("main", "retention"):
                mode = connection.exec_driver_sql(f"PRAGMA {schema}.journal_mode").scalar()
                if mode != "delete":
                    raise RuntimeError("Local deletion requires SQLite DELETE journaling")
                connection.exec_driver_sql(f"PRAGMA {schema}.synchronous = FULL")
            connection.exec_driver_sql("PRAGMA secure_delete = ON")
            connection.commit()
            with connection.begin():
                connection.exec_driver_sql("BEGIN IMMEDIATE")
                account = connection.exec_driver_sql(
                    "SELECT id, username FROM account WHERE id = ? AND id NOT IN (SELECT account_id FROM former_member)",
                    (account_id,),
                ).mappings().first()
                if account is None or connection.exec_driver_sql(
                    "SELECT 1 FROM account_deletion_request WHERE account_id = ?", (account_id,),
                ).first() is None:
                    return False
                if connection.exec_driver_sql(
                    "SELECT 1 FROM family_membership WHERE account_id = ? AND role = 'admin' AND departed_at IS NULL",
                    (account_id,),
                ).first():
                    raise AdministratorTransferRequired()
                administrators = dict(connection.exec_driver_sql(
                    "SELECT m.family_id, a.account_id FROM family_membership m JOIN family_membership a ON a.family_id = m.family_id "
                    "WHERE m.account_id = ? AND a.role = 'admin' AND a.departed_at IS NULL", (account_id,),
                ).all())
                former_id = "former-" + uuid4().hex
                connection.exec_driver_sql(
                    "INSERT INTO retention.deletion VALUES (?, ?, ?, ?)",
                    (deletion_key(account_id), former_id, now, json.dumps(administrators)),
                )
                purge_personal_data(connection, account, former_id, now, administrators)
        return True
    finally:
        engine.dispose()


def prune_audit(connection, now):
    connection.exec_driver_sql("DELETE FROM family_plan_history WHERE purge_after <= ?", (now,))


def maintain(path, now):
    directory = retention_directory(path)
    for file in directory.glob("backup-*.sqlite"):
        match = BACKUP_NAME.fullmatch(file.name)
        if match and int(match[1]) + BACKUP_LIFETIME <= now:
            file.unlink(missing_ok=True)
    engine = engine_for(path)
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("PRAGMA secure_delete = ON")
            prune_audit(connection, now)
    finally:
        engine.dispose()
    ledger = journal_path(path)
    if ledger.is_file():
        with closing(sqlite3.connect(ledger)) as journal, journal:
            journal.execute("DELETE FROM deletion WHERE deleted_at <= ?", (now - BACKUP_LIFETIME,))


def copy_database(source, destination):
    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as original:
        with closing(sqlite3.connect(destination)) as copy:
            original.backup(copy)


def managed_backup(path, now):
    path = Path(path).resolve()
    with database_lock(path):
        initialize_journal(path)
        maintain(path, now)
        backup = retention_directory(path) / f"backup-{now}-{uuid4().hex}.sqlite"
        with tempfile.NamedTemporaryFile(dir=backup.parent, prefix=".snapshot-") as staging:
            copy_database(path, staging.name)
            # The temporary file is closed and removed normally; publish via a sibling hard link.
            os.link(staging.name, backup)
    return backup


def managed_restore(path, snapshot, now):
    path = Path(path).resolve()
    snapshot = Path(snapshot).resolve()
    directory = retention_directory(path)
    match = BACKUP_NAME.fullmatch(snapshot.name)
    if snapshot.parent != directory or not match or not (int(match[1]) <= now < int(match[1]) + BACKUP_LIFETIME):
        raise ValueError("Choose an unexpired managed backup for this database")
    with database_lock(path, exclusive=True):
        ledger = journal_path(path)
        if not ledger.is_file():
            raise ValueError("The original independent deletion ledger is required")
        with tempfile.TemporaryDirectory(dir=path.parent, prefix=".restore-") as temp:
            staging = Path(temp) / "restored.sqlite"
            staging.touch(mode=0o600)
            copy_database(snapshot, staging)
            migrate(staging)
            engine = engine_for(staging)
            try:
                with closing(sqlite3.connect(ledger.resolve().as_uri() + "?mode=ro", uri=True)) as journal:
                    deleted = journal.execute(
                        "SELECT account_key, former_id, deleted_at, administrators FROM deletion "
                        "WHERE deleted_at >= ? ORDER BY deleted_at, rowid", (int(match[1]),),
                    ).fetchall()
                with engine.begin() as connection:
                    connection.exec_driver_sql("PRAGMA secure_delete = ON")
                    accounts = {deletion_key(row["id"]): row for row in connection.exec_driver_sql(
                        "SELECT id, username FROM account WHERE id NOT IN (SELECT account_id FROM former_member)",
                    ).mappings()}
                    for key, former, deleted_at, admins in deleted:
                        if key in accounts:
                            purge_personal_data(connection, accounts[key], former, deleted_at, json.loads(admins))
                    # A restored database never revives existing sessions or reusable export requests.
                    connection.exec_driver_sql("DELETE FROM session")
                    connection.exec_driver_sql("DELETE FROM export_request")
                    prune_audit(connection, now)
                    if (connection.exec_driver_sql("PRAGMA integrity_check").scalar() != "ok"
                            or connection.exec_driver_sql("PRAGMA foreign_key_check").first()):
                        raise ValueError("Restored database failed integrity validation")
            finally:
                engine.dispose()
            if any(path.with_name(path.name + suffix).exists() for suffix in ("-journal", "-wal", "-shm")):
                raise ValueError("The active database has SQLite sidecar files. Finish recovery before restoring.")
            os.replace(staging, path)
        maintain(path, now)
