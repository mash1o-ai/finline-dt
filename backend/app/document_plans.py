"""Reviewed private insurance, purchase and warranty details."""
import json
from datetime import date
from itertools import islice
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel, Field

from .asset_groups import attach
from .calendar_planning import scheduled_dates
from .forecast import LoanPlan, Rate, loan_operations
from .inventory import Label, Money, PositiveMoney, guided_cash_exists, owned_instrument


class Terms(BaseModel, extra="forbid"):
    target_revision: str
    insured: Label | None = None
    clause: str | None = Field(None,min_length=4,max_length=400)
    page: int | None = Field(None,ge=1,le=30)
    match: str | None = None
    create_asset: Label | None = None
    bank: Label | None = None
    product: Label | None = None
    network: Label | None = None
    reference: Label | None = None
    start: date
    amount: Money | None = None
    first_due: date | None = None
    frequency: Literal["monthly", "quarterly", "annually"] | None = None
    months: int | None = Field(None, ge=1, le=600)
    payment_months: int | None = Field(None, ge=1, le=600)
    cover: PositiveMoney | None = None
    down: Money = 0
    percent: Rate | None = None
    expiry: date | None = None


class Plan(BaseModel):
    instrument_id: str
    label: str
    kind: str
    terms: Terms
    count: int = 0
    total: int = 0
    instalment: int = 0
    last_due: date | None = None
    replaces: int = 0
    matches: list[dict] = Field(default_factory=list)
    asset: str | None = None


def history(db, actor):
    rows = db.exec_driver_sql(
        "SELECT p.details FROM document_plan p JOIN instrument i ON i.id=p.instrument_id WHERE i.owner_id=?",
        (actor,))
    return [Plan.model_validate_json(row[0]) for row in rows]


def bill(db, plan, due, amount, paid=False):
    key = uuid4().hex
    db.exec_driver_sql(
        "INSERT INTO cash_event (id,instrument_id,label,kind,due_on,gross_paise,credit_paise,certainty) "
        "VALUES (?,?,?,'bill',?,?,0,'confirmed')",
        (key, plan.instrument_id, plan.label, due.isoformat(), amount))
    if paid:
        db.exec_driver_sql("INSERT INTO cash_settlement VALUES (?,?,?,?,?,NULL,NULL)",
                           (uuid4().hex, key, uuid4().hex, due.isoformat(), amount))
        db.exec_driver_sql("UPDATE cash_event SET revision=revision+1 WHERE id=?", (key,))
    return key


def apply(db, user, row, terms, today, clock, confirm):
    iid = row["instrument_id"]
    item = owned_instrument(db, user["id"], iid)
    plan = Plan(instrument_id=iid, label=item["label"], kind=row["kind"], terms=terms)
    t = terms
    if item["archived"] or db.exec_driver_sql(
        "SELECT 1 FROM document_plan WHERE instrument_id=? AND digest=?", (iid, row["digest"])).first():
        raise HTTPException(409)
    if t.start.year > 9948 or (t.expiry and t.expiry < t.start):
        raise HTTPException(422)
    if t.clause or t.page or t.insured:
        if plan.kind!="Policy" or not all((t.clause,t.page,t.insured)):
            raise HTTPException(422)
        passage = db.exec_driver_sql("SELECT sections FROM document_passage WHERE document_id=? AND page=?",
                                     (row["id"], t.page)).scalar()
        if not passage or t.clause not in " ".join(json.loads(passage)):
            raise HTTPException(422)
    if (t.match or t.create_asset) and plan.kind!="Receipt":
        raise HTTPException(422)
    if plan.kind == "Card statement":
        if (item["category"] != "liability" or item["kind"] != "Credit card"
                or not t.bank or not t.product or t.start > today or t.expiry):
            raise HTTPException(422)
        if t.amount is not None and confirm:
            db.exec_driver_sql("INSERT INTO valuation (instrument_id,observed_on,amount_paise) VALUES (?,?,?)",
                               (iid, t.start.isoformat(), t.amount))
    elif plan.kind == "Warranty":
        if not t.expiry or t.amount:
            raise HTTPException(422)
    elif plan.kind == "Policy":
        if (item["category"] != "insurance" or not t.amount or not t.months or not t.payment_months
                or t.payment_months > t.months or not t.frequency or not t.first_due
                or t.first_due < t.start or t.expiry):
            raise HTTPException(422)
        interval = {"monthly": 1, "quarterly": 3, "annually": 12}[t.frequency]
        end = next(islice(scheduled_dates(t.start, None, date.max, "monthly"), t.payment_months, None))
        if t.first_due >= end:
            raise HTTPException(422)
        dates = list(islice(scheduled_dates(t.first_due, None, end, "monthly"), 0, None, interval))
        dates = [d for d in dates if d < end]
        plan.count, plan.last_due = len(dates), dates[-1]
        plan.total, plan.instalment = len(dates) * t.amount, t.amount
        if db.exec_driver_sql("SELECT 1 FROM commitment WHERE instrument_id=? AND closed_on IS NULL", (iid,)).first():
            raise HTTPException(409)
        future = db.exec_driver_sql(
            "SELECT e.id,e.revision FROM cash_event e WHERE e.instrument_id=? AND e.kind='bill' "
            "AND e.due_on>=? AND e.cancelled_at IS NULL", (iid, t.first_due.isoformat())).all()
        previous = db.exec_driver_sql(
            "SELECT event_ids FROM document_plan WHERE instrument_id=?", (iid,))
        managed = {key for r in previous for key in json.loads(r[0])}
        if any(key not in managed or revision != 1 for key, revision in future):
            raise HTTPException(409)
        plan.replaces = len(future)
        if confirm:
            for key, _ in future:
                db.exec_driver_sql("UPDATE cash_event SET cancelled_at=?,revision=revision+1 WHERE id=?",
                                   (int(clock()), key))
    elif plan.kind == "Receipt":
        if not t.amount or t.start > today or guided_cash_exists(db, iid, "bill", t.start.isoformat()):
            raise HTTPException(409)
        if t.create_asset:
            if item["kind"]!="EMI purchase" or t.match:
                raise HTTPException(422)
            if confirm:
                plan.asset = uuid4().hex
                db.exec_driver_sql("INSERT INTO instrument(id,owner_id,label,category,kind,notes) "
                                   "VALUES (?,?,?,'asset','Purchase','')",(plan.asset,user["id"],t.create_asset))
                db.exec_driver_sql("INSERT INTO valuation(instrument_id,observed_on,amount_paise) VALUES (?,?,?)",
                                   (plan.asset,str(t.start),t.amount))
                attach(db,user["id"],plan.asset,iid)
        if item["category"] == "liability" and item["kind"] == "EMI purchase":
            if (not t.first_due or not t.months or t.percent is None or t.down >= t.amount
                    or db.exec_driver_sql("SELECT 1 FROM loan_schedule_revision WHERE instrument_id=?", (iid,)).first()):
                raise HTTPException(409)
            loan = LoanPlan(instrument_id=iid, label=item["label"], kind=item["kind"],
                            rate_type=item["rate_type"] or "fixed", principal=t.amount-t.down,
                            percent=t.percent, months=t.months, first_due=t.first_due,
                            effective_on=t.start, source="Purchase receipt")
            _, schedule = loan_operations(clock)
            result = schedule(db, loan, user, row["id"])
            if any(change.action != "add" for change in result["schedule"]):
                raise HTTPException(409)
            plan.count, plan.last_due = len(result["schedule"]), result["schedule"][-1].due_on
            plan.instalment = result["repayment"]["emi_paise"]
            plan.total = t.down + sum(change.amount_paise for change in result["schedule"])
            if confirm:
                loan.approved = result["schedule"]
                schedule(db, loan, user, row["id"])
                if t.down:
                    bill(db, plan, t.start, t.down, True)
        elif item["category"] == "bill" and not (t.months or t.down or t.first_due or t.percent is not None):
            plan.total = t.amount
            plan.matches = [dict(r) for r in db.exec_driver_sql(
                "SELECT DISTINCT e.id,e.label,i.label AS card FROM cash_event e JOIN instrument i ON i.id=e.instrument_id "
                "JOIN cash_settlement s ON e.id=s.event_id WHERE i.owner_id=? AND i.kind='Credit card' "
                "AND e.kind='bill' AND s.settled_on=? AND s.amount_paise=? AND e.cancelled_at IS NULL ORDER BY e.id",
                (user["id"],str(t.start),t.amount)).mappings()]
            if t.match and t.match not in {r["id"] for r in plan.matches}:
                raise HTTPException(409)
            if confirm and plan.matches:
                if not t.match or any(p.terms.match==t.match for p in history(db,user["id"])):
                    raise HTTPException(409)
            elif confirm:
                bill(db, plan, t.start, t.amount, True)
        else:
            raise HTTPException(422)
    else:
        raise HTTPException(422)
    if confirm:
        ids = [bill(db, plan, d, t.amount) for d in dates] if plan.kind == "Policy" else []
        db.exec_driver_sql("INSERT INTO document_plan VALUES (?,?,?,?,?)",
                           (iid, row["digest"], row["id"], plan.model_dump_json(), json.dumps(ids)))
        db.exec_driver_sql("UPDATE instrument_document SET state='confirmed',decision=? WHERE id=?",
                           (plan.model_dump_json(), row["id"]))
    return plan
