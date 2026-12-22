"""Personal recurrence, reminders and deterministic income reservations."""

from calendar import monthrange
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from pydantic import BaseModel, Field, model_validator

from .storage import begin_snapshot
from .families import locked_write, mutation_identity
from .inventory import (
    EVENTS, INFLOWS, PAYOUTS, CashEventInput, PositiveMoney, Revision,
    cash_creation_id, event_view, event_views, guided_cash_exists, net_due, owned_event, owned_instrument,
)

HORIZON_DAYS = 90
ELIGIBLE_INCOME = {"earned_income", "passive_income"} | PAYOUTS


class CommitmentInput(CashEventInput):
    expected_interest_paise: None = None
    instrument_id: str
    starts_on: date
    frequency: Literal["weekly", "monthly", "yearly"]


class AssignmentInput(BaseModel):
    income_id: str
    requested_paise: PositiveMoney


class AssignmentsInput(BaseModel):
    revision: Revision
    priority: int = Field(default=100, ge=1, le=999, strict=True)
    assignments: list[AssignmentInput] = Field(max_length=50)

    @model_validator(mode="after")
    def unique_income(self):
        if len({assignment.income_id for assignment in self.assignments}) != len(self.assignments):
            raise ValueError("Duplicate income occurrence")
        return self


def scheduled_dates(start, after, through, frequency):
    if frequency == "weekly":
        step = max(0, (after - start).days // 7 + 1) if after else 0
        current = start + timedelta(weeks=step)
        while current <= through:
            yield current
            if (through - current).days < 7:
                break
            current += timedelta(days=7)
        return

    months_per_step = 1 if frequency == "monthly" else 12
    start_month = start.year * 12 + start.month - 1
    # Start in the cutoff month to preserve the original day after a short month.
    cutoff_month = after.year * 12 + after.month - 1 if after else start_month
    step = max(0, (cutoff_month - start_month) // months_per_step)
    last_month = through.year * 12 + through.month - 1
    for month_index in range(start_month + step * months_per_step, last_month + 1, months_per_step):
        year, month_zero = divmod(month_index, 12)
        month = month_zero + 1
        candidate = date(year, month, min(start.day, monthrange(year, month)[1]))
        if (after is None or candidate > after) and candidate <= through:
            yield candidate


def owner_commitments(connection, actor):
    return connection.exec_driver_sql(
        "SELECT c.* FROM commitment c JOIN instrument i ON i.id = c.instrument_id "
        "WHERE i.owner_id = ? ORDER BY c.starts_on, c.id", (actor,),
    ).mappings().all()


def materialize(connection, actor, through):
    created = 0
    for commitment in owner_commitments(connection, actor):
        previous = commitment["generated_through"]
        if commitment["closed_on"] is not None or (previous and previous >= through.isoformat()):
            continue
        for due in scheduled_dates(date.fromisoformat(commitment["starts_on"]),
                                   date.fromisoformat(previous) if previous else None,
                                   through, commitment["frequency"]):
            connection.exec_driver_sql(
                "INSERT INTO cash_event (id, instrument_id, label, kind, due_on, gross_paise, credit_paise, "
                "certainty, commitment_id, scheduled_on) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (uuid4().hex, commitment["instrument_id"], commitment["label"], commitment["kind"],
                 due.isoformat(), commitment["gross_paise"], commitment["credit_paise"],
                 commitment["certainty"], commitment["id"], due.isoformat()),
            )
            created += 1
        connection.exec_driver_sql(
            "UPDATE commitment SET generated_through = ? WHERE id = ?", (through.isoformat(), commitment["id"]),
        )
    return created


def income_lots(source, actuals, day):
    payout = source["kind"] in PAYOUTS
    # Returned principal and unclassified payout amounts stay outside income assignments.
    component = "interest_paise" if payout else "amount_paise"
    lots = [[row["settled_on"], row[component]] for row in actuals if row[component]]
    due = net_due(source)
    if (source["cancelled_at"] is None and source["certainty"] == "confirmed"
            and source["due_on"] is not None and source["due_on"] >= day and due is not None):
        remaining = due - sum(row["amount_paise"] for row in actuals)
        if payout:
            split = source["expected_interest_paise"]
            if split is None or any(row["interest_paise"] is None for row in actuals):
                return lots
            remaining_interest = split - sum(amount for _, amount in lots)
            remaining = remaining_interest if 0 <= remaining_interest <= remaining else 0
        if remaining > 0:
            lots.append([source["due_on"], remaining])
    return lots


def allocate(connection, actor, day):
    """Recompute coverage from dated income lots and current outstanding bills."""
    events = {row["id"]: row for row in connection.exec_driver_sql(EVENTS, (actor,)).mappings()}
    actuals = defaultdict(list)
    for payment in connection.exec_driver_sql(
        "SELECT s.* FROM cash_settlement s JOIN cash_event e ON e.id = s.event_id "
        "JOIN instrument i ON i.id = e.instrument_id WHERE i.owner_id = ? AND s.settled_on <= ?",
        (actor, day),
    ).mappings():
        actuals[payment["event_id"]].append(payment)
    remaining = {}
    for event_id, row in events.items():
        due = net_due(row)
        if row["kind"] in INFLOWS:
            continue
        remaining[event_id] = (
            0 if row["cancelled_at"] is not None else
            None if due is None else max(0, due - sum(p["amount_paise"] for p in actuals[event_id]))
        )

    assignments = connection.exec_driver_sql(
        "SELECT a.bill_id, a.income_id, a.requested_paise FROM income_assignment a "
        "JOIN cash_event b ON b.id = a.bill_id JOIN instrument i ON i.id = b.instrument_id "
        "WHERE i.owner_id = ? ORDER BY b.allocation_priority, b.due_on IS NULL, b.due_on, b.id, a.income_id",
        (actor,),
    ).mappings()
    lots_by_income = {}
    results = {bill: {"bill_id": bill, "remaining_paise": amount, "covered_paise": 0, "assignments": []}
               for bill, amount in remaining.items()}
    for assignment in assignments:
        bill_id, income_id = assignment["bill_id"], assignment["income_id"]
        bill, income = events[bill_id], events[income_id]
        result = results[bill_id]
        requested = assignment["requested_paise"]
        open_amount = (remaining[bill_id] or 0) - result["covered_paise"]
        limit = min(open_amount, requested)
        if income_id not in lots_by_income:
            lots_by_income[income_id] = sorted(
                income_lots(income, actuals[income_id], day), key=lambda lot: lot[0], reverse=True,
            )
        lots = lots_by_income[income_id]
        funded = 0
        if bill["due_on"] and limit > 0:
            # Use the latest eligible lot first so earlier cash stays available for earlier bills.
            for lot in lots:
                if lot[0] <= bill["due_on"]:
                    amount = min(lot[1], limit - funded)
                    lot[1] -= amount
                    funded += amount
                    if funded == limit:
                        break
        result["covered_paise"] += funded
        if remaining[bill_id] == 0:
            reason = "bill_closed"
        elif remaining[bill_id] is None or not bill["due_on"]:
            reason = "bill_details_missing"
        elif funded == requested:
            reason = "covered"
        elif funded == limit:
            reason = "bill_fully_funded"
        elif not lots:
            if income["cancelled_at"] is not None:
                reason = "income_cancelled"
            elif not income["due_on"]:
                reason = "income_date_unknown"
            elif income["due_on"] > bill["due_on"]:
                reason = "income_late"
            elif net_due(income) is None:
                reason = "income_amount_unknown"
            elif income["certainty"] != "confirmed":
                reason = "income_estimated"
            elif income["kind"] in PAYOUTS:
                reason = "income_split_unconfirmed"
            else:
                reason = "income_unavailable"
        elif all(lot[0] > bill["due_on"] for lot in lots):
            reason = "income_late"
        else:
            reason = "insufficient_or_reserved"
        result["assignments"].append({**assignment, "covered_paise": funded, "reason": reason})

    for result in results.values():
        amount = result["remaining_paise"]
        result["gap_paise"] = None if amount is None else amount - result["covered_paise"]
    return results


def calendar_router(engine, identity, clock, preview_origin):
    router = APIRouter(prefix="/api/v1", tags=["Calendar and allocation"])
    write_identity = mutation_identity(identity, preview_origin)

    def today():
        return datetime.fromtimestamp(clock(), UTC).date()

    @router.get("/commitments")
    def commitments(user=Depends(identity)):
        with engine.connect() as connection:
            return [dict(row) for row in owner_commitments(connection, user["id"])]

    @router.post("/commitments", status_code=201)
    def create_commitment(body: CommitmentInput, prevent_duplicate: bool = False,
                          key: str | None = Header(default=None, alias="Idempotency-Key", min_length=1, max_length=80),
                          user=Depends(write_identity)):
        day = today()
        if body.due_on is not None:
            raise HTTPException(422)
        commitment_id = cash_creation_id("commitment", user["id"], body.instrument_id, key)
        values = (body.label, body.kind, body.frequency, body.starts_on.isoformat(),
                  body.gross_paise, body.credit_paise, body.certainty)
        with locked_write(engine) as connection:
            if owned_instrument(connection, user["id"], body.instrument_id)["archived"]:
                raise HTTPException(409)
            existing = connection.exec_driver_sql(
                "SELECT label, kind, frequency, starts_on, gross_paise, credit_paise, certainty "
                "FROM commitment WHERE id = ? AND instrument_id = ?", (commitment_id, body.instrument_id),
            ).first()
            if existing is not None:
                if tuple(existing) != values:
                    raise HTTPException(409)
                return {"id": commitment_id}
            if body.starts_on < day:
                raise HTTPException(422)
            if prevent_duplicate and (
                guided_cash_exists(connection, body.instrument_id, body.kind, values[3])
                or connection.exec_driver_sql(
                    "SELECT 1 FROM commitment WHERE instrument_id = ? AND kind = ? AND starts_on = ? "
                    "AND closed_on IS NULL LIMIT 1", (body.instrument_id, body.kind, values[3]),
                ).first()
            ):
                raise HTTPException(409)
            connection.exec_driver_sql(
                "INSERT INTO commitment (id, instrument_id, label, kind, frequency, starts_on, gross_paise, "
                "credit_paise, certainty) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (commitment_id, body.instrument_id, *values),
            )
            materialize(connection, user["id"], day + timedelta(days=HORIZON_DAYS))
        return {"id": commitment_id}

    @router.post("/commitments/materialize")
    def refresh_schedule(user=Depends(write_identity)):
        through = today() + timedelta(days=HORIZON_DAYS)
        with locked_write(engine) as connection:
            count = materialize(connection, user["id"], through)
        return {"created": count, "through": through}

    @router.post("/commitments/{commitment_id}/close", status_code=204)
    def close(commitment_id: str, user=Depends(write_identity)):
        with locked_write(engine) as connection:
            commitment = connection.exec_driver_sql(
                "SELECT c.id, c.closed_on FROM commitment c JOIN instrument i ON i.id = c.instrument_id "
                "WHERE c.id = ? AND i.owner_id = ?", (commitment_id, user["id"]),
            ).first()
            if not commitment:
                raise HTTPException(404)
            if commitment.closed_on is None:
                day = today().isoformat()
                connection.exec_driver_sql("UPDATE commitment SET closed_on = ? WHERE id = ?", (day, commitment_id))
                # Preserve earlier occurrences and completed early payments. Cancel only remaining future obligations.
                connection.exec_driver_sql(
                    "UPDATE cash_event SET cancelled_at = ?, revision = revision + 1 "
                    "WHERE commitment_id = ? AND due_on > ? AND cancelled_at IS NULL AND "
                    "(gross_paise IS NULL OR gross_paise - credit_paise > coalesce(("
                    "SELECT sum(amount_paise) FROM cash_settlement WHERE event_id = cash_event.id), 0))",
                    (int(clock()), commitment_id, day),
                )
        return Response(status_code=204)

    @router.post("/occurrences/{event_id}/cancel", status_code=204)
    def cancel(event_id: str, user=Depends(write_identity)):
        with locked_write(engine) as connection:
            event = owned_event(connection, user["id"], event_id)
            if event["cancelled_at"] is None:
                if event_view(connection, event, today().isoformat())["remaining_paise"] == 0:
                    raise HTTPException(409)
                connection.exec_driver_sql(
                    "UPDATE cash_event SET cancelled_at = ?, revision = revision + 1 WHERE id = ?",
                    (int(clock()), event_id),
                )
        return Response(status_code=204)

    @router.get("/reminders")
    def reminders(user=Depends(identity)):
        day = today()
        with engine.connect() as connection:
            begin_snapshot(connection)
            events = event_views(
                connection, EVENTS + " AND e.due_on <= ? AND e.cancelled_at IS NULL AND NOT EXISTS ("
                "SELECT 1 FROM reminder_dismissal r WHERE r.event_id = e.id AND r.due_on = e.due_on)"
                " ORDER BY e.due_on, e.id", (user["id"], (day + timedelta(days=7)).isoformat()), day.isoformat(),
            )
            outstanding = []
            for event in events:
                if event["remaining_paise"] != 0:
                    outstanding.append({"id": event["id"], "label": event["label"], "due_on": event["due_on"],
                                        "remaining_paise": event["remaining_paise"], "overdue": event["overdue"]})
            return outstanding

    @router.post("/reminders/{event_id}/dismiss", status_code=204)
    def dismiss(event_id: str, user=Depends(write_identity)):
        with locked_write(engine) as connection:
            event = owned_event(connection, user["id"], event_id)
            if not event["due_on"] or event["cancelled_at"] is not None:
                raise HTTPException(409)
            connection.exec_driver_sql(
                "INSERT INTO reminder_dismissal VALUES (?, ?) ON CONFLICT DO NOTHING",
                (event_id, event["due_on"]),
            )
        return Response(status_code=204)

    @router.get("/income-allocations")
    def all_allocations(user=Depends(identity)):
        with engine.connect() as connection:
            begin_snapshot(connection)
            return list(allocate(connection, user["id"], today().isoformat()).values())

    @router.put("/occurrences/{bill_id}/allocations")
    def replace_assignments(bill_id: str, body: AssignmentsInput, user=Depends(write_identity)):
        with locked_write(engine) as connection:
            bill = owned_event(connection, user["id"], bill_id)
            if bill["kind"] in INFLOWS:
                raise HTTPException(422)
            day = today().isoformat()
            if bill["revision"] != body.revision or event_view(connection, bill, day)["remaining_paise"] == 0:
                raise HTTPException(409)
            for assignment in body.assignments:
                income = owned_event(connection, user["id"], assignment.income_id)
                if income["kind"] not in ELIGIBLE_INCOME:
                    raise HTTPException(422)
            connection.exec_driver_sql("DELETE FROM income_assignment WHERE bill_id = ?", (bill_id,))
            for assignment in body.assignments:
                connection.exec_driver_sql(
                    "INSERT INTO income_assignment VALUES (?, ?, ?)",
                    (bill_id, assignment.income_id, assignment.requested_paise),
                )
            connection.exec_driver_sql(
                "UPDATE cash_event SET allocation_priority = ?, revision = revision + 1 WHERE id = ?",
                (body.priority, bill_id),
            )
            return allocate(connection, user["id"], day)[bill_id]

    return router
