"""Opt-in PostgreSQL erasure. Enrol once before taking managed snapshots."""
import json
import os
import argparse
import time
from uuid import uuid4

import psycopg
from .local_retention import BACKUP_LIFETIME

from .local_retention import AdministratorTransferRequired, deletion_key, prune_audit, purge_personal_data
from .storage import begin_write, configured_database, engine_for


def journal():
    return psycopg.connect(os.environ["FINLIFE_DELETION_DSN"], connect_timeout=5)


def enrol(engine):
    token = uuid4().hex
    with engine.begin() as db:
        begin_write(db)
        db.exec_driver_sql("CREATE TABLE retention_binding(token text PRIMARY KEY, applied bigint NOT NULL)")
        db.exec_driver_sql("INSERT INTO retention_binding VALUES (?,0)", (token,))
        with journal() as log:
            # The ledger connection must never resolve to the application database.
            if log.execute("SELECT to_regclass('public.account')").fetchone()[0]:
                raise ValueError("Use a dedicated empty ledger database")
            log.execute("CREATE TABLE checkpoint(token text PRIMARY KEY, latest bigint NOT NULL)")
            log.execute("INSERT INTO checkpoint VALUES (%s,0)", (token,))
            log.execute("CREATE TABLE erasure(seq bigint PRIMARY KEY, subject text UNIQUE NOT NULL, "
                        "alias text UNIQUE NOT NULL, erased bigint NOT NULL, successors text NOT NULL)")


def checkpoint(db, log, restoring=False):
    token, applied = db.exec_driver_sql("SELECT token, applied FROM retention_binding").one()
    row = log.execute("SELECT latest FROM checkpoint WHERE token=%s", (token,)).fetchone()
    if not row or (applied > row[0] if restoring else applied != row[0]):
        raise RuntimeError("Retention checkpoint mismatch. Reconcile offline.")
    if row[0] and not log.execute("SELECT 1 FROM erasure WHERE seq=%s", (row[0],)).fetchone():
        raise RuntimeError("Missing ledger tail")
    return row[0]


def erase(engine, actor, now):
    with engine.begin() as db:
        begin_write(db)
        account = db.exec_driver_sql(
            "SELECT id,username FROM account JOIN account_deletion_request ON account_id=id WHERE id=?",
            (actor,)).mappings().first()
        if not account:
            return False
        if db.exec_driver_sql("SELECT 1 FROM family_membership WHERE account_id=? AND role='admin' "
                              "AND departed_at IS NULL", (actor,)).first():
            raise AdministratorTransferRequired()
        admins = dict(db.exec_driver_sql(
            "SELECT m.family_id,a.account_id FROM family_membership m JOIN family_membership a "
            "ON m.family_id=a.family_id WHERE m.account_id=? AND a.role='admin' AND a.departed_at IS NULL",
            (actor,)).all())
        alias = "former-" + uuid4().hex
        purge_personal_data(db, account, alias, now, admins)
        # Commit the independent intent before the application transaction can acknowledge success.
        with journal() as log:
            log.execute("SET LOCAL synchronous_commit=on")
            seq = checkpoint(db, log)+1
            log.execute("INSERT INTO erasure VALUES (%s,%s,%s,%s,%s)",
                        (seq, deletion_key(actor), alias, now, json.dumps(admins)))
            log.execute("UPDATE checkpoint SET latest=%s", (seq,))
        db.exec_driver_sql("UPDATE retention_binding SET applied=?", (seq,))
    return True


def reconcile(engine, snapshot_at=None):
    restore = snapshot_at is not None
    if restore and not 0 <= time.time()-snapshot_at < BACKUP_LIFETIME:
        raise ValueError("Invalid or expired restore point")
    with engine.begin() as db:
        begin_write(db)
        with journal() as log:
            latest = checkpoint(db, log, restore)
            records = log.execute("SELECT * FROM erasure ORDER BY seq").fetchall()
        if len(records)!=latest or any(r[0]!=n for n,r in enumerate(records,1)):
            raise RuntimeError("Incomplete deletion ledger")
        accounts = {deletion_key(r["id"]):r for r in db.exec_driver_sql(
            "SELECT id,username FROM account WHERE id NOT IN (SELECT account_id FROM former_member)").mappings()}
        for _,key,alias,when,admins in records:
            if key in accounts:
                if not restore:
                    raise RuntimeError("Deletion replay required")
                purge_personal_data(db, accounts[key], alias, when, json.loads(admins))
        if db.exec_driver_sql("SELECT 1 FROM family f WHERE NOT EXISTS (SELECT 1 FROM family_membership m "
                              "WHERE m.family_id=f.id AND m.role='admin' AND m.departed_at IS NULL)").first():
            raise RuntimeError("Unresolved family administrator. Keep restore offline.")
        if restore:
            db.exec_driver_sql("DELETE FROM session")
            db.exec_driver_sql("DELETE FROM export_request")
            db.exec_driver_sql("DELETE FROM account_deletion_request")
            db.exec_driver_sql("UPDATE retention_binding SET applied=?", (latest,))
        prune_audit(db, int(time.time()))


def startup(engine):
    with engine.connect() as db:
        enrolled = db.exec_driver_sql("SELECT to_regclass('public.retention_binding')").scalar()
    if enrolled or os.getenv("FINLIFE_DELETION_DSN"):
        reconcile(engine)


def guard(engine):
    with engine.connect() as db, journal() as log:
        checkpoint(db, log)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("enrol")
    commands.add_parser("reconcile").add_argument("--snapshot-at", type=int, required=True)
    args = parser.parse_args()
    engine = engine_for(configured_database())
    if engine.dialect.name != "postgresql":
        parser.error("Configure PostgreSQL first")
    if args.command == "enrol":
        enrol(engine)
    else:
        reconcile(engine, args.snapshot_at)
