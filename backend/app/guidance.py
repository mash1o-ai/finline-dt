"""Reviewed personal entry and read-only financial guidance."""
import csv
import hashlib
import io
import json
import re
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .calendar_planning import materialize, scheduled_dates
from .calculation_rules import Rate
from .document_plans import history
from .families import locked_write, mutation_identity
from .forecast import LoanPlan, loan_operations, make_forecast
from .inventory import ACTIVE_GRANT_JOINS, INFLOWS, Label, Money, PositiveMoney, owned_instrument
from .storage import begin_snapshot


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()


class Draft(BaseModel, extra="forbid"):
    kind: Literal["Salary", "Home loan", "SIP", "Insurance"]
    label: Label
    amount: PositiveMoney
    frequency: Literal["monthly", "yearly"]
    start: date
    loan_id: str | None = None
    effective: date | None = None
    percent: Rate | None = None
    months: int | None = Field(None, ge=1, le=600)


class Batch(BaseModel, extra="forbid"):
    rows: list[Draft] = Field(min_length=1, max_length=12)
    key: Label
    approval: str | None = None


PRODUCTS = {"Salary": ("income", "earned_income"), "SIP": ("investment", "investment_contribution"),
            "Insurance": ("insurance", "bill")}


def batch(db, user, body, today, apply_plan):
    owner = user["id"]
    request_id = digest([owner, body.key])
    inputs = body.model_dump(mode="json", exclude={"approval"})
    prior = db.exec_driver_sql("SELECT approval FROM entry_batch WHERE request_id=?", (request_id,)).scalar()
    if prior:
        if prior != digest([inputs, body.approval]):
            raise HTTPException(409)
        return {"saved": True}
    baseline = make_forecast(db, owner, today, 90)
    before = digest(baseline)
    loans = []
    updated = set()
    trial = db.begin_nested()
    for index, row in enumerate(body.rows):
        if row.start < today or row.start.year > 9949:
            raise HTTPException(422)
        if row.kind == "Home loan":
            if None in (row.effective, row.percent, row.months) or row.frequency != "monthly":
                raise HTTPException(422)
            shared = []
            rate_type = "floating"
            if row.loan_id:
                if row.loan_id in updated:
                    raise HTTPException(409)
                updated.add(row.loan_id)
                item = owned_instrument(db, owner, row.loan_id)
                if item["label"] != row.label or item["kind"] != row.kind:
                    raise HTTPException(409)
                rate_type = item["rate_type"] or rate_type
                shared = db.exec_driver_sql(
                    "SELECT f.name FROM instrument i" + ACTIVE_GRANT_JOINS + " JOIN family f ON f.id=g.family_id " +
                    " WHERE i.id=? AND g.revoked_at IS NULL AND m.departed_at IS NULL "
                    "AND m.invitation_id IS NOT DISTINCT FROM g.membership_invitation_id ORDER BY g.family_id",
                    (row.loan_id,)).scalars().all()
            plan = LoanPlan(instrument_id=row.loan_id, kind=row.kind, label=row.label, principal=row.amount,
                            months=row.months, percent=row.percent, effective_on=row.effective, first_due=row.start,
                            rate_type=rate_type, source="Reviewed entry")
            key = digest([request_id, index])
            preview = apply_plan(db, plan, user, key)
            loans.append(dict(label=row.label, schedule=[r.model_dump(mode="json") for r in preview["schedule"]],
                              families=shared, effective=row.effective, principal=row.amount))
            plan.approved = preview["schedule"]
            iid = apply_plan(db, plan, user, key)["instrument_id"]
        else:
            if row.loan_id or row.effective or row.percent is not None or row.months is not None:
                raise HTTPException(422)
            iid = uuid4().hex
            category, kind = PRODUCTS[row.kind]
            db.exec_driver_sql("INSERT INTO instrument(id,owner_id,label,category,kind,notes) VALUES (?,?,?,?,?,'')",
                               (iid, owner, row.label, category, row.kind))
            db.exec_driver_sql(
                "INSERT INTO commitment(id,instrument_id,label,kind,frequency,starts_on,gross_paise,credit_paise,certainty) "
                "VALUES (?,?,?,?,?,?,?,0,'confirmed')",
                (uuid4().hex, iid, row.label, kind, row.frequency, row.start.isoformat(), row.amount))
    materialize(db, owner, today + timedelta(days=90))
    after = make_forecast(db, owner, today, 90)
    def closing(report):
        return report["series"][-1]["available_cash_paise"] if report["series"] else report["starting_cash_paise"]
    summary = dict(loans=loans, opening=closing(baseline), closing=closing(after), gap=after["first_gap"])
    token = digest([owner, today, before, inputs, summary])
    if body.approval is None:
        trial.rollback()
        return dict(**summary, approval=token)
    if token != body.approval:
        raise HTTPException(409)
    db.exec_driver_sql("INSERT INTO entry_batch VALUES (?,?,?)", (request_id, iid, digest([inputs, token])))
    trial.commit()
    return {"saved": True}


class Credits(BaseModel, extra="forbid"):
    account: Label
    csv: str = Field(max_length=500000)
    row: int | None = None
    classification: Literal["Salary", "Transfer"] | None = None
    approval: str | None = None
    match: str | None = None


def candidates(db, owner, day, amount, account):
    return [dict(row) for row in db.exec_driver_sql(
        "SELECT e.id, i.label, i.id AS instrument, i.related_id, e.revision, "
        "(SELECT sum(amount_paise) FROM cash_settlement WHERE event_id=e.id) AS paid, "
        "EXISTS(SELECT 1 FROM bank_credit WHERE event_id=e.id) AS credited, "
        "EXISTS(SELECT 1 FROM payroll_component WHERE event_id=e.id) AS payroll "
        "FROM cash_event e JOIN instrument i ON i.id=e.instrument_id WHERE i.owner_id=? AND i.kind='Salary' "
        "AND e.kind='earned_income' AND e.due_on=? AND e.gross_paise=? AND e.cancelled_at IS NULL "
        "AND NOT i.archived ORDER BY e.id", (owner, day, amount)).mappings()
        if row["related_id"] in (None, account)]


def credit_rows(db, owner, body, today):
    account = owned_instrument(db, owner, body.account)
    if account["category"] != "account" or account["archived"]:
        raise HTTPException(409)
    reader = csv.reader(io.StringIO(body.csv.lstrip("\ufeff")), strict=True)
    if next(reader, []) != ["Date", "Description", "Credit", "Reference"]:
        raise HTTPException(422)
    file_hash = digest(body.csv)
    rows = []
    for number, fields in enumerate(reader, 2):
        if number > 501 or any("\x00" in field for field in fields):
            raise HTTPException(422)
        try:
            day, description, value, reference = map(str.strip, fields)
            if (date.fromisoformat(day).isoformat() != day or day > today.isoformat()
                    or not 0 < len(description) <= 160 or not 0 < len(reference) <= 80
                    or not re.fullmatch(r"\d{1,13}(?:\.\d{1,2})?", value)):
                raise ValueError
            amount = int(Decimal(value)*100)
            if not 0 < amount <= 10**15:
                raise ValueError
        except ValueError:
            rows.append(dict(row=number, error="Check date, description, positive INR credit and reference"))
            continue
        fingerprint = digest([owner, body.account, reference])
        saved = db.exec_driver_sql("SELECT details,event_id FROM bank_credit WHERE fingerprint=?", (fingerprint,)).first()
        details = dict(day=day, amount=amount, description=description, reference=reference)
        if saved and json.loads(saved.details)["credit"] != details:
            rows.append(dict(row=number, error="Reference already used for a different credit"))
            continue
        matches = candidates(db, owner, day, amount, body.account)
        token = digest([file_hash, fingerprint, number, details, matches, account["revision"]])
        if number == body.row:
            if not body.classification or not body.approval:
                raise HTTPException(422)
            if saved:
                if json.loads(saved.details)["classification"] != body.classification:
                    raise HTTPException(409)
            else:
                if token != body.approval:
                    raise HTTPException(409)
                event = None
                if body.classification == "Salary":
                    event = salary_credit(db, owner, body, matches, day, amount)
                db.exec_driver_sql("INSERT INTO bank_credit VALUES (?,?,?,?,?,?)",
                    (fingerprint, body.account, event, file_hash, number,
                     json.dumps(dict(credit=details, classification=body.classification))))
        rows.append(dict(**details, row=number, approval=token, matches=matches,
                         saved=json.loads(saved.details)["classification"] if saved else None))
    if not rows or (body.row is not None and not any(r["row"] == body.row and "error" not in r for r in rows)):
        raise HTTPException(422)
    return rows


def salary_credit(db, owner, body, matches, day, amount):
    if matches:
        match = next((r for r in matches if r["id"] == body.match), None)
        if not match or match["paid"] not in (None, amount) or match["credited"]:
            raise HTTPException(409)
        event = match["id"]
        if match["paid"]:
            return event
    else:
        if body.match:
            raise HTTPException(409)
        iid, event = uuid4().hex, uuid4().hex
        db.exec_driver_sql("INSERT INTO instrument(id,owner_id,label,kind,category,notes,related_id) "
                           "VALUES (?,?,'Salary','Salary','income','',?)", (iid, owner, body.account))
        db.exec_driver_sql("INSERT INTO cash_event(id,instrument_id,label,kind,due_on,gross_paise,credit_paise,certainty) "
                           "VALUES (?,?,'Net salary','earned_income',?,?,0,'confirmed')", (event, iid, day, amount))
    db.exec_driver_sql("INSERT INTO cash_settlement VALUES (?,?,?,?,?,NULL,NULL)",
                       (uuid4().hex, event, uuid4().hex, day, amount))
    db.exec_driver_sql("UPDATE cash_event SET revision=revision+1 WHERE id=?", (event,))
    return event


def changes(db, owner, today, account):
    start = (today - timedelta(days=30)).isoformat()
    delta = None
    observations = []
    if account:
        item = owned_instrument(db, owner, account)
        if item["category"] != "account" or item["archived"]:
            raise HTTPException(404)
        values = db.exec_driver_sql(
            "SELECT observed_on,amount_paise FROM valuation WHERE instrument_id=? AND observed_on<=? "
            "ORDER BY observed_on DESC,id DESC", (account, today.isoformat())).all()
        if values:
            end = values[0]
            prior = next((r for r in values if r[0] < end[0]), None)
            if prior:
                start, today = prior[0], date.fromisoformat(end[0])
                delta = end[1] - prior[1]
                observations = [dict(day=r[0],amount=r[1]) for r in (prior,end)]
    rows = db.exec_driver_sql(
        "SELECT i.id AS instrument,i.label AS source,i.kind AS product,e.id,e.label,e.kind,s.settled_on AS day,"
        "s.amount_paise AS amount,coalesce(b.account_id,CASE WHEN i.category='account' THEN i.id ELSE i.related_id END) AS account "
        "FROM cash_settlement s JOIN cash_event e ON e.id=s.event_id JOIN instrument i ON i.id=e.instrument_id "
        "LEFT JOIN bank_credit b ON b.event_id=e.id WHERE i.owner_id=? AND s.settled_on>? AND s.settled_on<=? "
        "ORDER BY s.settled_on,s.id", (owner,start,today.isoformat())).mappings()
    entries = [dict(r, amount=r["amount"] if r["kind"] in INFLOWS else -r["amount"])
               for r in rows if not account or r["account"] == account]
    total = sum(r["amount"] for r in entries)
    return dict(start=start, end=today, observations=observations, change=delta, recorded=total, remainder=None if delta is None else delta-total,
                entries=sorted(entries, key=lambda r: -abs(r["amount"])))


class Purchase(BaseModel, extra="forbid"):
    baseline: str
    reserve: Money
    price: PositiveMoney
    card_due: date
    cashback: Money = 0
    reward_on: date | None = None
    verified: bool = False
    emi: PositiveMoney
    first_due: date
    months: int = Field(ge=1, le=12)
    saving: PositiveMoney
    card_fee: Money | None = None
    emi_fee: Money | None = None
    goal: Money = 0


def compare(body, base, today):
    end = today + timedelta(days=366)
    if (not today <= body.card_due <= end or not today <= body.first_due <= end or body.cashback > body.price
            or body.cashback and (not body.verified or not body.reward_on or not today <= body.reward_on <= end)):
        raise HTTPException(422)
    dates = list(scheduled_dates(body.first_due, None, end, "monthly"))[:body.months]
    wait = (body.price + body.saving - 1)//body.saving
    if len(dates) != body.months or wait > 12:
        raise HTTPException(422)
    later = list(scheduled_dates(today, today, end, "monthly"))[wait-1]
    options = {"Cash": [(today, -body.price)],
               "Card": [(body.card_due, -body.price)] + ([(body.reward_on, body.cashback)] if body.cashback else []),
               "EMI": [(d, -body.emi) for d in dates],
               "Wait": [(later, -body.price)]}
    for name, fee in (("Card",body.card_fee), ("EMI",body.emi_fee)):
        if fee:
            options[name].append((today, -fee))
    results = []
    for name, payments in options.items():
        cash = base["starting_cash_paise"]
        movements = {date.fromisoformat(r["date"]): r["cash_change_paise"] for r in base["series"]}
        movements.setdefault(today, 0)
        for day, amount in payments:
            movements[day] = movements.get(day, 0) + amount
        breach = None
        if cash is not None:
            for day, amount in sorted(movements.items()):
                cash += amount
                if cash < body.reserve and breach is None:
                    breach = day
        cost = -sum(amount for _,amount in payments)
        unknown = (name=="Card" and body.card_fee is None) or (name=="EMI" and body.emi_fee is None)
        delay = None
        if body.goal and cash is not None and not unknown:
            short = max(0, body.goal + body.reserve - cash)
            delay = (short + body.saving-1)//body.saving - (max(0,short-cost)+body.saving-1)//body.saving
        results.append(dict(name=name, payments=sorted(payments), cost=None if unknown else cost,
                            breach=breach, delay=delay))
    eligible = [r for r in results if not r["breach"]]
    best = None
    if eligible and not base["missing_inputs"] and None not in (body.card_fee, body.emi_fee):
        best = min(eligible,key=lambda r:r["cost"])["name"]
    return dict(options=results, best=best)


def router(engine, identity, clock, origin):
    api = APIRouter(prefix="/api/v1/guidance", tags=["Personal guidance"])
    writer = mutation_identity(identity, origin)
    _, apply_plan = loan_operations(clock)

    def today():
        return datetime.fromtimestamp(clock(), UTC).date()

    @api.post("/entries", response_model=dict)
    def entries(body: Batch, user=Depends(writer)):
        """Review recurring entries and loan changes. Resubmit with approval to commit atomically."""
        with locked_write(engine) as db:
            return batch(db, user, body, today(), apply_plan)

    @api.post("/credits", response_model=list[dict])
    def credits(body: Credits, user=Depends(writer)):
        """Review INR CSV rows. Confirm one reference against the selected account."""
        with locked_write(engine) as db:
            try:
                rows = credit_rows(db, user["id"], body, today())
                return credit_rows(db, user["id"], body.model_copy(update={"row":None}), today()) if body.row else rows
            except csv.Error:
                raise HTTPException(422) from None

    @api.get("/changes", response_model=dict)
    def explain(account: str | None = None, user=Depends(identity)):
        with engine.connect() as db:
            begin_snapshot(db)
            return changes(db, user["id"], today(), account)

    @api.get("/weekly", response_model=dict)
    def weekly(essentials: int | None = None, user=Depends(identity)):
        day = today()
        with engine.connect() as db:
            begin_snapshot(db)
            base = make_forecast(db, user["id"], day, 366)
            warranty = [p for p in history(db, user["id"]) if p.kind=="Warranty" and p.terms.expiry
                        and day <= p.terms.expiry <= day + timedelta(days=90)]
            maturities = [dict(row) for row in db.exec_driver_sql(
                "SELECT id,label,matures_on FROM instrument WHERE owner_id=? AND NOT archived "
                "AND matures_on BETWEEN ? AND ? ORDER BY matures_on",
                (user["id"], day.isoformat(), (day+timedelta(days=90)).isoformat())).mappings()]
            actual = changes(db, user["id"], day, None)
        liquid = base["starting_cash_paise"]
        months = None
        if essentials and essentials > 0 and liquid is not None and not any(
                r["code"] in ("opening_balance","unreconciled_settlement","stale_opening_balance")
                for r in base["missing_inputs"]):
            months = round(max(0,liquid)/essentials, 2)
        return dict(maturities=maturities, baseline=digest(base), months=months, warranty=warranty,
                    recent=[r for r in actual["entries"] if r["day"] > (day-timedelta(days=7)).isoformat()],
                    **{k: base[k] for k in ("as_of","starting_cash_paise","first_gap","opening_observations",
                                           "recorded_change_paise","missing_inputs","series")})

    @api.post("/purchase", response_model=dict)
    def purchase(body: Purchase, user=Depends(writer)):
        """Compare four alternatives over the same 366-day baseline without writing events."""
        day = today()
        with engine.connect() as db:
            begin_snapshot(db)
            base = make_forecast(db, user["id"], day, 366)
            if digest(base) != body.baseline:
                raise HTTPException(409)
            return compare(body, base, day)

    return api
