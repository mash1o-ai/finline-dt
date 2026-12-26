"""Read-only personal cash forecast and audited lender schedule updates."""

import json
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field, model_validator

from . import scenarios, asset_groups
from .storage import begin_snapshot
from .calculation_rules import Accrual, Rate, LoanRate, Rule, RuleKey, accrue, loan_rate, repayment_preview
from .calendar_planning import owner_commitments, scheduled_dates
from .families import locked_write, mutation_identity
from .inventory import (
    BALANCE_STALE_DAYS, EVENTS, INFLOWS, INSTRUMENTS, PAYOUTS, Label, PositiveMoney, Revision,
    cash_creation_id, event_views, owned_event, owned_instrument,
)


class LoanInstalment(BaseModel):
    action: Literal["replace", "add", "cancel"] = "replace"
    event_id: str | None = None
    revision: Revision | None = None
    due_on: date | None = None
    amount_paise: PositiveMoney | None = None

    @model_validator(mode="after")
    def required_fields(self):
        if self.action == "add":
            if self.event_id is not None or self.revision is not None:
                raise ValueError("A new instalment cannot reference an existing event")
        elif self.event_id is None or self.revision is None:
            raise ValueError("A revision requires an existing event and its revision")
        if self.action != "cancel" and (self.due_on is None or self.amount_paise is None):
            raise ValueError("Enter the lender's date and amount")
        return self


class LoanPlan(BaseModel):
    asset_id: str | None = None
    instrument_id: str | None = None
    label: Label
    kind: Label
    rate_type: Literal["fixed", "floating", "hybrid"]
    principal: PositiveMoney
    percent: Rate
    months: int = Field(ge=1, le=600)
    effective_on: date
    first_due: date
    source: Label
    approved: list[LoanInstalment] | None = Field(default=None, max_length=600)


class LenderRevision(BaseModel):
    source: Label
    effective_on: date | None = None
    reset_on: date | None = None
    treatment: Literal["emi", "tenure", "both"] | None = None
    verified: bool = False
    instalments: list[LoanInstalment] = Field(default_factory=list, max_length=600)
    rate: LoanRate | None = None

    @model_validator(mode="after")
    def unique_events(self):
        ids = [entry.event_id for entry in self.instalments if entry.event_id is not None]
        if len(set(ids)) != len(ids):
            raise ValueError("Each instalment can only appear once")
        return self


def read_rules(connection, owner, key=None):
    query = "SELECT terms FROM calculation_rule WHERE owner_id = ?"
    args = (owner,)
    if key:
        query += " AND product = ? AND jurisdiction = ?"
        args += (key.product, key.jurisdiction)
    return [Rule.model_validate_json(row[0]) for row in connection.exec_driver_sql(
        query + " ORDER BY product, jurisdiction, starts_on", args)]


def loan_history(connection, owner, instrument=None, cutoff=None):
    query = (
        "SELECT r.* FROM loan_schedule_revision r JOIN instrument i ON i.id = r.instrument_id "
        "WHERE i.owner_id = ?"
    )
    args = (owner,)
    if instrument is not None:
        query += " AND r.instrument_id = ?"
        args += (instrument,)
    if cutoff is not None:
        query += " AND r.recorded_at < ?"
        args += (cutoff,)
    return [{**row, "terms": json.loads(row["terms"]), "previous_schedule": json.loads(row["previous_schedule"])}
            for row in connection.exec_driver_sql(query + " ORDER BY r.id DESC", args).mappings()]


def expected_events(connection, owner, day, end):
    events = event_views(connection, EVENTS + " AND (e.due_on IS NULL OR e.due_on <= ?)", (owner, end), day)
    for commitment in owner_commitments(connection, owner):
        if commitment["closed_on"]:
            continue
        previous = commitment["generated_through"]
        for due in scheduled_dates(date.fromisoformat(commitment["starts_on"]),
                                   date.fromisoformat(previous) if previous else None,
                                   date.fromisoformat(end), commitment["frequency"]):
            slot = due.isoformat()
            amount = commitment["gross_paise"]
            yield {**commitment, "commitment_id": commitment["id"], "id": f'{commitment["id"]}:{slot}', "due_on": slot,
                   "direction": "in" if commitment["kind"] in INFLOWS else "out",
                   "remaining_paise": None if amount is None else amount - commitment["credit_paise"],
                   "settled_paise": 0, "expected_interest_paise": None}
    yield from events


def make_forecast(connection, owner, as_of, horizon, streams=None):
    day = as_of.isoformat()
    end = (as_of + timedelta(days=horizon)).isoformat()
    instruments = {row["id"]: row for row in connection.exec_driver_sql(
        INSTRUMENTS + " WHERE i.owner_id = ?", (day, owner)).mappings()}
    accounts = [row for row in instruments.values() if row["category"] == "account" and not row["archived"]]
    balances = {row["id"]: row for row in accounts if row["amount_paise"] is not None}
    missing = []

    def flag(code, label, ref=None):
        missing.append({"code": code, "label": label, "id": ref})

    for account in accounts:
        if account["id"] not in balances:
            flag("opening_balance", account["label"], account["id"])
        elif (as_of - date.fromisoformat(account["observed_on"])).days > BALANCE_STALE_DAYS:
            flag("stale_opening_balance", account["label"], account["id"])
    if not accounts:
        flag("opening_balance", "Add a dated cash account balance")
    cutoffs = {row["observed_on"] for row in balances.values()}
    common_cutoff = next(iter(cutoffs)) if len(cutoffs) == 1 and len(balances) == len(accounts) else None
    opening = sum(row["amount_paise"] for row in balances.values()) if balances else None
    replay = 0
    if cutoffs:
        actuals = connection.exec_driver_sql(
            "SELECT e.instrument_id, e.kind, s.settled_on, s.amount_paise, b.account_id "
            "FROM cash_settlement s JOIN cash_event e ON s.event_id = e.id "
            "JOIN instrument i ON e.instrument_id = i.id LEFT JOIN bank_credit b ON b.event_id=e.id "
            "WHERE i.owner_id = ? AND s.settled_on > ? AND s.settled_on <= ?",
            (owner, min(cutoffs), day),
        ).mappings()
        uncertain = set()
        for actual in actuals:
            instrument = instruments[actual["instrument_id"]]
            account_id = instrument["id"] if instrument["category"] == "account" else instrument["related_id"]
            linked = instruments.get(actual["account_id"] or account_id)
            if linked is not None and linked["category"] == "account":
                balance = balances.get(account_id)
                cutoff = balance["observed_on"] if balance else None
            else:
                cutoff = common_cutoff
            if cutoff is None:
                uncertain.add(instrument["id"])
            elif actual["settled_on"] > cutoff:
                replay += actual["amount_paise"] * (1 if actual["kind"] in INFLOWS else -1)
        for instrument_id in sorted(uncertain):
            flag("unreconciled_settlement", instruments[instrument_id]["label"], instrument_id)

    movements = defaultdict(list)
    dated_inflow = False
    for event in sorted(expected_events(connection, owner, day, end), key=lambda item: item["id"]):
        remaining, due = event["remaining_paise"], event["due_on"]
        if not remaining and remaining is not None:
            continue
        if remaining is None or due is None:
            flag("missing_amount" if remaining is None else "missing_date", event["label"], event["id"])
            continue
        incoming = event["direction"] == "in"
        if incoming and due < day:
            flag("overdue_inflow", event["label"], event["id"])
            continue
        if streams is not None and event["kind"] in {"earned_income", "passive_income"}:
            source = event.get("commitment_id") or event["id"]
            streams.setdefault(source, []).append({
                "label": event["label"], "due_on": due, "remaining_paise": remaining})
        dated_inflow |= incoming
        income = remaining if event["kind"] in {"earned_income", "passive_income"} else 0
        principal = 0
        if event["kind"] in PAYOUTS:
            interest = event["expected_interest_paise"]
            settlements = event.get("settlements", [])
            if interest is None or any(payment["interest_paise"] is None for payment in settlements):
                flag("missing_payout_split", event["label"], event["id"])
                income = principal = None
            else:
                income = interest - sum(payment["interest_paise"] for payment in settlements)
                if not 0 <= income <= remaining:
                    flag("inconsistent_payout_split", event["label"], event["id"])
                    income = principal = None
                else:
                    principal = remaining - income
        movements[max(day, due)].append({"kind": event["kind"], "commitment_id": event.get("commitment_id"), "id": event["id"], "label": event["label"], "due_on": due,
                                        "cash_paise": remaining if incoming else -remaining,
                                        "income_paise": income, "returned_principal_paise": principal,
                                        "certainty": event["certainty"], "instrument_id": event["instrument_id"]})
    if not dated_inflow:
        flag("missing_inflow", "No dated inflow in this forecast window")

    latest_loans = {}
    active_rates = {}
    cutoff = datetime.combine(as_of + timedelta(days=1), datetime.min.time(), UTC).timestamp()
    for revision in loan_history(connection, owner, cutoff=cutoff):
        latest_loans.setdefault(revision["instrument_id"], revision)
        terms = revision["terms"]
        if (revision["status"] == "confirmed" and
                max(terms["effective_on"], terms["reset_on"]) <= day):
            active_rates.setdefault(revision["instrument_id"], terms.get("resolved_rate"))
    applicable_loans = []
    for loan in latest_loans.values():
        instrument_id = loan["instrument_id"]
        label = instruments[instrument_id]["label"]
        if loan["status"] == "pending":
            flag("unconfirmed_loan_revision", label, instrument_id)
        rate = loan["terms"].get("resolved_rate")
        if rate and rate["status"] in {"missing_rule", "missing_contract_terms"}:
            flag("incomplete_loan_rate", label, instrument_id)
        differences = loan["terms"].get("modeled_differences", [])
        if differences:
            flag("loan_model_difference", label, instrument_id)
        applicable_loans.append({"instrument_id": instrument_id, "status": loan["status"],
                                 "source": loan["terms"]["source"], "rate": rate, "current_rate": active_rates.get(instrument_id),
                                 "modeled_differences": differences})

    cash = None if opening is None else opening + replay
    starting_cash = cash
    cash_before_estimated_receipts = cash
    first_gap = None
    if cash is not None and cash < 0:
        first_gap = {"date": day, "amount_paise": -cash}
    first_gap_before_estimated_receipts = first_gap
    series = []
    for movement_day, entries in sorted(movements.items()):
        change = sum(entry["cash_paise"] for entry in entries)
        if cash is not None:
            cash += change
            cash_before_estimated_receipts += sum(
                entry["cash_paise"] for entry in entries
                if entry["cash_paise"] < 0 or entry["certainty"] == "confirmed"
            )
            if first_gap_before_estimated_receipts is None and cash_before_estimated_receipts < 0:
                first_gap_before_estimated_receipts = {
                    "date": movement_day, "amount_paise": -cash_before_estimated_receipts,
                }
            if first_gap is None and cash < 0:
                first_gap = {"date": movement_day, "amount_paise": -cash}
        series.append({"date": movement_day, "cash_change_paise": change, "available_cash_paise": cash,
                       "events": entries})
    return {"scope": "individual", "currency": "INR", "as_of": day, "horizon_days": horizon,
            "opening_paise": opening, "opening_observations": [
                {"id": row["id"], "label": row["label"], "date": row["observed_on"], "paise": row["amount_paise"]}
                for row in sorted(balances.values(), key=lambda item: item["id"])],
            "recorded_change_paise": replay, "starting_cash_paise": starting_cash, "series": series,
            "first_gap": first_gap, "first_gap_before_estimated_receipts": first_gap_before_estimated_receipts,
            "missing_inputs": missing, "loan_revisions": applicable_loans,
            "rule_versions": [loan["rate"]["rule"] for loan in applicable_loans
                              if loan["rate"] and loan["rate"].get("rule")]}


def forecast_router(engine, identity, clock, preview_origin):
    router = APIRouter(prefix="/api/v1", tags=["forecast"])
    write_identity = mutation_identity(identity, preview_origin)

    def today():
        return datetime.fromtimestamp(clock(), UTC).date()

    def scenario_snapshot(user):
        with engine.connect() as connection:
            begin_snapshot(connection)
            return scenarios.snapshot(connection, user["id"], today(), make_forecast)

    @router.get("/scenarios/inputs", response_model=scenarios.Inputs)
    def scenario_inputs(user=Depends(identity)):
        return scenario_snapshot(user)[0]

    @router.post("/scenarios/compare", response_model=scenarios.Comparison)
    def compare_scenario(body: scenarios.Scenario, user=Depends(write_identity)):
        return scenarios.compare(body, *scenario_snapshot(user))

    @router.get("/forecast")
    def forecast(horizon_days: Literal["30", "90"] = "90", as_of: date | None = None, user=Depends(identity)):
        day = as_of or today()
        if day > today() or day > date.max - timedelta(days=int(horizon_days)):
            raise HTTPException(422)
        with engine.connect() as connection:
            begin_snapshot(connection)
            return make_forecast(connection, user["id"], day, int(horizon_days))

    @router.get("/calculation-rules")
    def catalog(user=Depends(identity)):
        with engine.connect() as connection:
            return read_rules(connection, user["id"])

    @router.post("/calculation-rules", status_code=201)
    def add_rule(body: Rule, close_previous: bool = False, user=Depends(write_identity)):
        with locked_write(engine) as connection:
            previous_rules = read_rules(connection, user["id"], body)
            for previous in previous_rules:
                if (close_previous and previous.ends_before is None and previous.starts_on < body.starts_on
                        and previous.version != body.version):
                    closed = previous.model_copy(update={"ends_before": body.starts_on})
                    connection.exec_driver_sql(
                        "UPDATE calculation_rule SET ends_before = ?, terms = ? "
                        "WHERE owner_id = ? AND product = ? AND jurisdiction = ? AND version = ?",
                        (body.starts_on.isoformat(), closed.model_dump_json(), user["id"], body.product,
                         body.jurisdiction, previous.version),
                    )
                    continue
                if previous.version == body.version or (
                    (body.ends_before is None or previous.starts_on < body.ends_before) and
                    (previous.ends_before is None or body.starts_on < previous.ends_before)
                ):
                    raise HTTPException(409, "Effective intervals overlap or version already exists")
            connection.exec_driver_sql("INSERT INTO calculation_rule VALUES (?, ?, ?, ?, ?, ?, ?)", (
                user["id"], body.product, body.jurisdiction, body.version, body.starts_on.isoformat(),
                body.ends_before.isoformat() if body.ends_before else None, body.model_dump_json(),
            ))
        return body

    @router.post("/calculation-rules/accrual")
    def accrual_preview(body: Accrual, user=Depends(identity)):
        with engine.connect() as connection:
            return accrue(body, read_rules(connection, user["id"], body))

    @router.post("/loan-rates/preview")
    def rate_preview(body: LoanRate, user=Depends(identity)):
        with engine.connect() as connection:
            result = loan_rate(body, read_rules(connection, user["id"], body))
            return {**result, "repayment": repayment_preview(body, result)}

    @router.get("/instruments/{instrument_id}/loan-revisions")
    def revisions(instrument_id: str, user=Depends(identity)):
        with engine.connect() as connection:
            owned_instrument(connection, user["id"], instrument_id)
            return loan_history(connection, user["id"], instrument_id)

    @router.post("/instruments/{instrument_id}/loan-revisions", status_code=201)
    def revise(instrument_id: str, body: LenderRevision, user=Depends(write_identity),
               key: str | None = Header(default=None, alias="Idempotency-Key", min_length=1, max_length=80)):
        with locked_write(engine) as connection:
            return save_revision(connection, instrument_id, body, user, key)

    @router.post("/loan-plans")
    def plan(body: LoanPlan, user=Depends(write_identity),
             key: str = Header(alias="Idempotency-Key", min_length=1, max_length=80)):
        with locked_write(engine) as connection:
            return apply_plan(connection, body, user, key)

    save_revision, apply_plan = loan_operations(clock)
    return router


def loan_operations(clock):
    """Use the same repayment rules inside standalone and document transactions."""
    def today():
        return datetime.fromtimestamp(clock(), UTC).date()

    def save_revision(connection, instrument_id, body, user, key, plan=None):
        instrument = owned_instrument(connection, user["id"], instrument_id)
        if instrument["category"] != "liability" or instrument["archived"]:
            raise HTTPException(409)
        request_terms = body.model_dump(mode="json")
        if key is None and any(change.action == "add" for change in body.instalments):
            raise HTTPException(422, "An idempotency key is required to add an instalment")
        if key is not None:
            saved = connection.exec_driver_sql(
                "SELECT id, status, terms, previous_schedule FROM loan_schedule_revision "
                "WHERE instrument_id = ? AND request_key = ?", (instrument_id, key),
            ).mappings().first()
            if saved:
                terms = json.loads(saved["terms"])
                original = {field: terms[field] for field in request_terms}
                if request_terms != original:
                    raise HTTPException(409)
                return {**saved, "terms": terms, "previous_schedule": json.loads(saved["previous_schedule"])}
        previous = []
        current_day = today().isoformat()
        ready = bool(body.verified and body.effective_on and body.reset_on and body.treatment and body.instalments)
        terms = dict(request_terms)
        if plan:
            terms["plan"] = plan
        if body.rate:
            if body.rate.reset_on != body.reset_on:
                raise HTTPException(422)
            result = loan_rate(body.rate, read_rules(connection, user["id"], body.rate))
            terms["resolved_rate"] = {**result, "repayment": repayment_preview(body.rate, result)}
        if ready:
            effective = max(body.effective_on, body.reset_on).isoformat()
            minimum = max(current_day, effective)
            applied = []
            for change in body.instalments:
                due = change.due_on.isoformat() if change.due_on else None
                if due is not None and due < minimum:
                    raise HTTPException(409, "The new date precedes the prospective revision")
                payload = change.model_dump(mode="json")
                if change.action == "add":
                    duplicate = connection.exec_driver_sql(
                        "SELECT 1 FROM cash_event WHERE instrument_id = ? AND kind = 'debt_payment' "
                        "AND due_on = ? AND cancelled_at IS NULL LIMIT 1", (instrument_id, due),
                    ).first()
                    if duplicate:
                        raise HTTPException(409, "An instalment already exists for that date")
                    event_id = uuid4().hex
                    connection.exec_driver_sql(
                        "INSERT INTO cash_event (id, instrument_id, label, kind, due_on, gross_paise, "
                        "credit_paise, certainty) VALUES (?, ?, ?, 'debt_payment', ?, ?, 0, 'confirmed')",
                        (event_id, instrument_id, instrument["label"], due, change.amount_paise),
                    )
                    applied.append({**payload, "event_id": event_id})
                    continue
                event = owned_event(connection, user["id"], change.event_id)
                paid = connection.exec_driver_sql(
                    "SELECT 1 FROM cash_settlement WHERE event_id = ? LIMIT 1", (change.event_id,)).first()
                if (event["instrument_id"] != instrument_id or event["kind"] != "debt_payment"
                        or event["revision"] != change.revision or event["cancelled_at"] is not None
                        or paid or event["due_on"] is None or event["due_on"] < minimum):
                    raise HTTPException(409, "Only current, unpaid future instalments can be revised")
                previous.append(dict(event))
                if change.action == "cancel":
                    connection.exec_driver_sql(
                        "UPDATE cash_event SET cancelled_at = ?, revision = revision + 1 WHERE id = ?",
                        (int(clock()), change.event_id),
                    )
                else:
                    connection.exec_driver_sql(
                        "UPDATE cash_event SET due_on = ?, gross_paise = ?, certainty = 'confirmed', "
                        "revision = revision + 1 WHERE id = ?", (due, change.amount_paise, change.event_id),
                    )
                applied.append(payload)
            terms["applied"] = applied
            result = terms.get("resolved_rate", {}).get("repayment")
            if result and result.get("status") == "illustrative":
                modeled = result["emi_paise"]
                terms["modeled_differences"] = [
                    {"event_id": row["event_id"], "modeled_emi_paise": modeled,
                     "lender_emi_paise": row["amount_paise"]}
                    for row in applied if row["amount_paise"] is not None and row["amount_paise"] != modeled and not plan
                ]
        status = "confirmed" if ready else "pending"
        result = connection.exec_driver_sql(
            "INSERT INTO loan_schedule_revision "
            "(instrument_id, recorded_at, request_key, status, terms, previous_schedule) "
            "VALUES (?, ?, ?, ?, ?, ?) RETURNING id",
            (instrument_id, int(clock()), key, status, json.dumps(terms, default=str), json.dumps(previous)),
        )
        return {"id": result.scalar_one(), "status": status, "terms": terms, "previous_schedule": previous}

    def apply_plan(connection, body, user, key):
        owner = user["id"]
        instrument_id = body.instrument_id or cash_creation_id("loan", owner, "", key)
        inputs = body.model_dump(mode="json", exclude={"approved"})
        if body.asset_id is None:
            inputs.pop("asset_id")
        else:
            if body.instrument_id:
                raise HTTPException(422)
            asset_groups.check_asset(connection, owner, body.asset_id)
        saved = connection.exec_driver_sql(
            "SELECT terms FROM loan_schedule_revision WHERE instrument_id = ? AND request_key = ?",
            (instrument_id, key),
        ).first()
        if saved:
            owned_instrument(connection, owner, instrument_id)
            if json.loads(saved[0]).get("plan") != inputs:
                raise HTTPException(409)
            return {"instrument_id": instrument_id}
        minimum = max(today(), body.effective_on)
        if body.first_due < minimum or body.first_due.year > 9949:
            raise HTTPException(422)
        rate = LoanRate(product=body.kind, jurisdiction="IN", mode="fixed", as_of=body.effective_on,
                        contracted_percent=body.percent, reset_on=body.effective_on,
                        outstanding_paise=body.principal, remaining_months=body.months, repayment_treatment="emi")
        result = repayment_preview(rate, loan_rate(rate, []))
        if not result or result["status"] != "illustrative":
            raise HTTPException(422)
        existing = []
        anchor = body.first_due
        if body.instrument_id:
            item = owned_instrument(connection, owner, instrument_id)
            if item["category"] != "liability" or item["archived"] or item["kind"] != body.kind:
                raise HTTPException(409)
            if any(c["instrument_id"] == instrument_id and c["kind"] == "debt_payment" and not c["closed_on"]
                   for c in owner_commitments(connection, owner)):
                raise HTTPException(409)
            history = loan_history(connection, owner, instrument_id)
            if any((row["terms"].get("effective_on") or "") > body.effective_on.isoformat() for row in history):
                raise HTTPException(409)
            # A February reset must not permanently shift a month-end due day.
            for prior in history:
                plan = prior["terms"].get("plan")
                if plan:
                    anchor = max(anchor, date.fromisoformat(plan["first_due"]), key=lambda d: d.day)
            existing = connection.exec_driver_sql(
                "SELECT id, revision, due_on FROM cash_event WHERE instrument_id = ? AND cancelled_at IS NULL "
                "AND kind = 'debt_payment' AND due_on >= ? ORDER BY due_on, id",
                (instrument_id, minimum.isoformat()),
            ).mappings().all()
            if existing and existing[0]["due_on"] != body.first_due.isoformat():
                raise HTTPException(409)
            if connection.exec_driver_sql(
                "SELECT 1 FROM cash_settlement s JOIN cash_event e ON e.id = s.event_id WHERE e.instrument_id = ? "
                "AND e.kind = 'debt_payment' AND e.due_on >= ? LIMIT 1", (instrument_id, minimum.isoformat())
            ).first():
                raise HTTPException(409)
        changes = []
        dates = scheduled_dates(anchor, body.first_due - timedelta(days=1), date.max, "monthly")
        for index in range(max(len(existing), result["months"])):
            row = existing[index] if index < len(existing) else None
            ref = {"event_id": row["id"], "revision": row["revision"]} if row else {}
            if index >= result["months"]:
                changes.append(LoanInstalment(action="cancel", **ref))
                continue
            due = next(dates)
            if row:
                due = date.fromisoformat(row["due_on"])
            amount = result["final_emi_paise"] if index == result["months"] - 1 else result["emi_paise"]
            if amount > 1_000_000_000_000_000:
                raise HTTPException(422)
            changes.append(LoanInstalment(action="replace" if row else "add", due_on=due,
                                          amount_paise=amount, **ref))
        if len(changes) > 600:
            raise HTTPException(409)
        due_dates = [change.due_on for change in changes if change.due_on]
        if due_dates != sorted(set(due_dates)):
            raise HTTPException(409)
        if body.approved is None:
            return {"schedule": changes, "repayment": result}
        if changes != body.approved:
            raise HTTPException(409)
        if not body.instrument_id:
            connection.exec_driver_sql(
                "INSERT INTO instrument (id, owner_id, label, category, kind, notes, rate_type) "
                "VALUES (?, ?, ?, 'liability', ?, '', ?)",
                (instrument_id, owner, body.label, body.kind, body.rate_type),
            )
            if body.asset_id:
                asset_groups.attach(connection, owner, body.asset_id, instrument_id)
        connection.exec_driver_sql(
            "INSERT INTO valuation (instrument_id, observed_on, amount_paise) VALUES (?, ?, ?)",
            (instrument_id, body.effective_on.isoformat(), body.principal),
        )
        revision = LenderRevision(source=body.source, effective_on=body.effective_on, reset_on=body.effective_on,
                                  treatment="emi", verified=True, rate=rate, instalments=changes)
        save_revision(connection, instrument_id, revision, user, key, inputs)
        return {"instrument_id": instrument_id}
    return save_revision, apply_plan
