"""Authenticated, freshly scoped exports and local account deletion."""

from datetime import UTC, datetime
import json
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field

from .families import family_scope, locked_write, mutation_identity
from .family_dashboard import family_report
from .local_retention import AdministratorTransferRequired, erase_local_account
from .storage import PASSWORDS, begin_snapshot

EXPORT_SECONDS = 15 * 60


class ConfirmPassword(BaseModel):
    password: str = Field(min_length=1, max_length=256)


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


def account_controls_router(engine, identity, clock, preview_origin, path, clear_deleted_session, local_retention):
    router = APIRouter(prefix="/api/v1/me", tags=["Account data controls"])
    writer = mutation_identity(identity, preview_origin)
    ready = "ready_to_confirm" if local_retention else "pending_policy_review"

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
        if not local_retention:
            raise HTTPException(404)
        confirm(user, body.password)
        try:
            if not erase_local_account(path, user["id"], int(clock())):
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
