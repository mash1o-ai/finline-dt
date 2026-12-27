"""Authenticated, freshly scoped exports and local account deletion."""

import json
from datetime import UTC, datetime
from hashlib import sha256
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field

from .families import family_scope, locked_write, mutation_identity
from .family_dashboard import family_report
from .demo_finance import load_examples
from . import finance_versions, hosted_retention
from .local_retention import clear_personal_finances, AdministratorTransferRequired, erase_local_account
from .storage import PASSWORDS, begin_snapshot

EXPORT_SECONDS = 15 * 60


class ConfirmPassword(BaseModel):
    password: str = Field(min_length=1, max_length=256)


class FinanceReset(ConfirmPassword, extra="forbid"):
    confirmation: Literal["RESET"]
    snapshot: str = Field(min_length=64, max_length=64)


class RestoreFinance(ConfirmPassword, extra="forbid"):
    confirmation: Literal["RESTORE"]


class LedgerSummary(BaseModel):
    versions: list[finance_versions.Version] = Field(default_factory=list)
    records: int
    documents: int
    rules: int
    snapshot: str


def ledger_summary(db, owner):
    digest = sha256(owner.encode())
    counts = {}
    for key, query in (
        ("records", "SELECT id,revision FROM instrument WHERE owner_id=? ORDER BY id"),
        ("documents", "SELECT d.id,d.state,d.history FROM instrument_document d JOIN instrument i ON i.id=d.instrument_id "
                      "WHERE i.owner_id=? ORDER BY d.id"),
        ("rules", "SELECT terms FROM calculation_rule WHERE owner_id=? ORDER BY product,jurisdiction,version"),
        ("schedules", "SELECT c.id,c.closed_on FROM commitment c JOIN instrument i ON i.id=c.instrument_id "
                      "WHERE i.owner_id=? ORDER BY c.id"),
        ("groups", "SELECT g.asset_id,g.part_id FROM asset_part g JOIN instrument i ON i.id=g.asset_id "
                   "WHERE i.owner_id=? ORDER BY g.part_id"),
        ("loans", "SELECT r.id FROM loan_schedule_revision r JOIN instrument i ON i.id=r.instrument_id "
                  "WHERE i.owner_id=? ORDER BY r.id"),
        ("grants", "SELECT g.instrument_id,g.family_id,g.revoked_at FROM instrument_grant g "
                   "JOIN instrument i ON i.id=g.instrument_id WHERE i.owner_id=? ORDER BY g.instrument_id,g.family_id"),
        ("events", "SELECT e.id,e.revision FROM cash_event e JOIN instrument i ON i.id=e.instrument_id "
                   "WHERE i.owner_id=? ORDER BY e.id"),
        ("values", "SELECT v.id FROM valuation v JOIN instrument i ON i.id=v.instrument_id "
                   "WHERE i.owner_id=? ORDER BY v.id"),
    ):
        counts[key] = 0
        digest.update(key.encode())
        for row in db.exec_driver_sql(query, (owner,)):
            counts[key] += 1
            digest.update(json.dumps(tuple(row)).encode())
    return LedgerSummary(records=counts["records"], documents=counts["documents"],
                         rules=counts["rules"], snapshot=digest.hexdigest())


class ExportInput(ConfirmPassword):
    family_id: str | None = Field(default=None, max_length=80)


def personal_export(connection, account_id):
    # Select local business data only. Credentials, sessions, grants and retry keys are outside this export.
    queries = {
        "instruments": "SELECT * FROM instrument WHERE owner_id = ? ORDER BY id",
        "valuations": "SELECT v.* FROM valuation v JOIN instrument i ON i.id = v.instrument_id WHERE i.owner_id = ? ORDER BY v.id",
        "occurrences": "SELECT e.* FROM cash_event e JOIN instrument i ON i.id = e.instrument_id WHERE i.owner_id = ? ORDER BY e.id",
        "settlements": "SELECT s.id, s.event_id, s.settled_on, s.amount_paise, s.interest_paise, s.principal_paise "
                       "FROM cash_settlement s JOIN cash_event e ON e.id = s.event_id "
                       "JOIN instrument i ON i.id = e.instrument_id WHERE i.owner_id = ? ORDER BY s.id",
        "commitments": "SELECT c.* FROM commitment c JOIN instrument i ON i.id = c.instrument_id WHERE i.owner_id = ? ORDER BY c.id",
        "loan_schedule_history": "SELECT r.id, r.instrument_id, r.recorded_at, r.status, r.terms, r.previous_schedule "
                                 "FROM loan_schedule_revision r JOIN instrument i ON i.id = r.instrument_id "
                                 "WHERE i.owner_id = ? ORDER BY r.id",
        "income_assignments": "SELECT a.* FROM income_assignment a JOIN cash_event e ON e.id = a.bill_id "
                              "JOIN instrument i ON i.id = e.instrument_id WHERE i.owner_id = ? ORDER BY a.bill_id, a.income_id",
    }
    records = {
        key: [dict(row) for row in connection.exec_driver_sql(query, (account_id,)).mappings()]
        for key, query in queries.items()
    }
    rules = connection.exec_driver_sql("SELECT terms FROM calculation_rule WHERE owner_id = ? "
                                       "ORDER BY product, jurisdiction, starts_on", (account_id,))
    records["calculation_rules"] = [json.loads(row.terms) for row in rules]
    return {"scope": "individual", "currency": "INR", **records}


def account_controls_router(engine, identity, clock, preview_origin, path, clear_deleted_session, local_retention, managed=False):
    router = APIRouter(prefix="/api/v1/me", tags=["Account data controls"])
    writer = mutation_identity(identity, preview_origin)
    ready = "ready_to_confirm" if local_retention or managed else "pending_policy_review"

    def confirm(user, password):
        now = int(clock())
        key = "reauth:" + user["id"]
        with locked_write(engine) as connection:
            connection.exec_driver_sql("DELETE FROM login_attempt WHERE expires <= ?", (now,))
            attempts = connection.exec_driver_sql(
                "INSERT INTO login_attempt VALUES (?, 1, ?) ON CONFLICT(key) "
                "DO UPDATE SET count = login_attempt.count + 1 RETURNING count", (key, now + 60),
            ).scalar_one()
            value = connection.exec_driver_sql("SELECT password_hash FROM account WHERE id = ?", (user["id"],)).scalar()
        if attempts > 5:
            raise HTTPException(429)
        if value is None or not PASSWORDS.verify(password, value):
            raise HTTPException(403)

    @router.get("/finances", response_model=LedgerSummary)
    def review_finances(user=Depends(identity)):
        with engine.connect() as db:
            begin_snapshot(db)
            summary = ledger_summary(db, user["id"])
            summary.versions = finance_versions.available(db, user["id"], int(clock()))
            return summary

    @router.post("/finances/demo", status_code=204)
    def demo(user=Depends(writer)):
        """Populate only an empty personal ledger. Never replace existing records."""
        with locked_write(engine) as db:
            state = ledger_summary(db, user["id"])
            if state.records or state.rules:
                raise HTTPException(409)
            load_examples(db, user["id"], datetime.fromtimestamp(clock(), UTC).date(), clock)
        return Response(status_code=204)

    @router.post("/finances/reset", status_code=204)
    def reset_finances(body: FinanceReset, user=Depends(writer)):
        """Clear the reviewed personal ledger and its documents. Preserve account and group history."""
        confirm(user, body.password)
        with locked_write(engine) as db:
            state = ledger_summary(db, user["id"])
            if state.snapshot != body.snapshot or not (state.records or state.rules):
                raise HTTPException(409)
            finance_versions.archive(db, user["id"], int(clock()), state)
            clear_personal_finances(db, user["id"])
            db.exec_driver_sql("DELETE FROM export_request WHERE account_id=? AND family_id IS NULL", (user["id"],))
        return Response(status_code=204)

    @router.post("/finances/versions/{version_id}/restore", status_code=204)
    def restore_version(version_id: str, body: RestoreFinance, user=Depends(writer)):
        """Restore an unexpired personal version into an empty ledger without any family grants."""
        confirm(user, body.password)
        with locked_write(engine) as db:
            state = ledger_summary(db, user["id"])
            if state.records or state.rules:
                raise HTTPException(409)
            finance_versions.restore(db, user["id"], version_id, int(clock()))
        return Response(status_code=204)

    @router.post("/exports", status_code=201)
    def create_export(body: ExportInput, user=Depends(writer)):
        confirm(user, body.password)
        export_id, now = uuid4().hex, int(clock())
        with locked_write(engine) as connection:
            if body.family_id is not None:
                family_scope(connection, body.family_id, user["id"])
            connection.exec_driver_sql("DELETE FROM export_request WHERE expires_at <= ?", (now,))
            connection.exec_driver_sql(
                "INSERT INTO export_request (id, account_id, family_id, expires_at) VALUES (?, ?, ?, ?)",
                (export_id, user["id"], body.family_id, now + EXPORT_SECONDS),
            )
        return {"id": export_id, "expires_at": now + EXPORT_SECONDS}

    @router.get("/exports/{export_id}")
    def download(export_id: str, response: Response, user=Depends(identity)):
        now = int(clock())
        with engine.connect() as connection:
            begin_snapshot(connection)
            grant = connection.exec_driver_sql(
                "SELECT family_id FROM export_request WHERE id = ? AND account_id = ? AND expires_at > ?",
                (export_id, user["id"], now),
            ).first()
            if grant is None:
                raise HTTPException(404)
            if grant.family_id is None:
                report = personal_export(connection, user["id"])
            else:
                family = family_scope(connection, grant.family_id, user["id"])
                report = family_report(connection, family, user["id"], datetime.fromtimestamp(now, UTC).date(), 90)
        response.headers["Content-Disposition"] = 'attachment; filename="finlife-export.json"'
        return report

    @router.get("/deletion-request")
    def deletion_status(user=Depends(identity)):
        with engine.connect() as connection:
            requested = connection.exec_driver_sql(
                "SELECT requested_at FROM account_deletion_request WHERE account_id = ?", (user["id"],),
            ).scalar()
        return {"status": ready if requested is not None else "not_requested",
                "requested_at": requested}

    @router.put("/deletion-request")
    def request_deletion(body: ConfirmPassword, user=Depends(writer)):
        confirm(user, body.password)
        with locked_write(engine) as connection:
            connection.exec_driver_sql(
                "INSERT INTO account_deletion_request VALUES (?, ?) ON CONFLICT(account_id) DO NOTHING",
                (user["id"], int(clock())),
            )
            requested = connection.exec_driver_sql(
                "SELECT requested_at FROM account_deletion_request WHERE account_id = ?", (user["id"],),
            ).scalar_one()
        return {"status": ready, "requested_at": requested}

    @router.post("/deletion-request/execute", status_code=204)
    def execute_deletion(body: ConfirmPassword, user=Depends(writer)):
        if not (local_retention or managed):
            raise HTTPException(404)
        confirm(user, body.password)
        try:
            erase, target = (hosted_retention.erase, engine) if managed else (erase_local_account, path)
            if not erase(target, user["id"], int(clock())):
                raise HTTPException(404)
        except AdministratorTransferRequired:
            raise HTTPException(409) from None
        return clear_deleted_session(user["id"])

    @router.delete("/deletion-request", status_code=204)
    def withdraw_deletion(user=Depends(writer)):
        with locked_write(engine) as connection:
            connection.exec_driver_sql("DELETE FROM account_deletion_request WHERE account_id = ?", (user["id"],))
        return Response(status_code=204)

    return router
