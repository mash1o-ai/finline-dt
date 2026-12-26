"""Owner-only simulations, evidence and rights-checked report previews."""
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from itertools import combinations, islice
import json
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .calculation_rules import LoanRate, Rate, repayment_preview
from .calendar_planning import scheduled_dates
from .dashboard import assemble_dashboard
from .document_plans import history
from .families import family_scope, locked_write, mutation_identity
from .family_dashboard import family_report
from .forecast import make_forecast
from .guidance import digest
from .inventory import Money, PositiveMoney, owned_instrument
from .storage import begin_snapshot


def personal(db, owner, day):
    report = assemble_dashboard(db, owner, day, 30)
    flows = report["monthly_cash_flow"]
    transfers = defaultdict(int)
    entries = []
    for row in db.exec_driver_sql(
        "SELECT s.settled_on,e.label,e.kind,s.amount_paise FROM cash_settlement s "
        "JOIN cash_event e ON e.id=s.event_id JOIN instrument i ON i.id=e.instrument_id "
        "WHERE i.owner_id=? AND s.settled_on BETWEEN ? AND ? ORDER BY s.settled_on,s.id",
        (owner, flows[0]["month"]+"-01", day.isoformat())):
        when, label, kind, amount = row
        if kind in ("transfer_in","transfer_out"):
            transfers[when[:7]] += amount if kind=="transfer_in" else -amount
        entries.append(dict(day=when, label=label, kind=kind, amount=amount))
    months = []
    for row in flows:
        count = row["recorded_count"]
        months.append(dict(period=row["month"], recorded_count=count,
                           income=row["income_paise"] if count else None,
                           expense=row["outflows_paise"] if count else None,
                           transfers=transfers[row["month"]] if count else None,
                           unknown_splits=row["unknown_payout_splits"] if count else None))
    observed = [m for m in months if m["recorded_count"]]
    annual = {key: sum(m[key] for m in observed) if observed else None
              for key in ("income", "expense", "transfers", "unknown_splits")}
    annual["observed_months"] = len(observed)
    values = []
    for item in report["items"]:
        observations = item["valuations"]
        amounts = [r["amount_paise"] for r in observations]
        change = amounts[-1]-amounts[0] if len(amounts)>1 and None not in (amounts[0],amounts[-1]) else None
        values.append(dict(label=item["label"], kind=item["kind"], category=item["category"],
                           amount=item["amount_paise"], observed=item["observed_on"], status=item["value_status"],
                           change=change, first=observations[0]["observed_on"] if observations else None))
    investments = [i for i in values if i["category"]=="investment"]
    debt = sum(r["outflow_breakdown"].get("debt_payment",0) for r in flows)
    income = annual["income"]
    policies = [p for p in history(db,owner) if p.kind=="Policy"]
    cash = report["forecast"]["starting_cash_paise"]
    health = {
        "Debt payments / income": f"{100*debt/income:.1f}%" if income else "Income missing",
        "Insurance": f"{len(policies)} policy schedules on file",
        "Savings / income": f"{100*(income-annual['expense'])/income:.1f}%" if income else "Income missing",
        "Retirement": ", ".join(i["label"]+" · "+i["status"] for i in investments
                                 if i["kind"] in ("EPF","NPS","PPF")) or "No retirement scheme recorded",
        "Diversification": f"{len(set(i['kind'] for i in investments))} investment types · "
                           f"{sum(i['status']!='recorded' for i in investments)} stale or missing",
        "Cash stability": f"{sum(r['surplus_paise']<0 for r in flows)} of {len(observed)} recorded months with negative surplus" if observed else "No recorded activity",
        "Completeness": f"{sum(i['status']=='recorded' for i in values)} of {len(values)} current balances" if values else "No balances recorded"}
    return dict(as_of=day.isoformat(), months=months, annual=annual, entries=entries, values=values,
                health=health, cash=cash)


def duplicates(db, owner, day):
    groups = defaultdict(list)
    for row in db.exec_driver_sql(
        "SELECT i.id,i.label,e.id AS event,e.due_on,e.revision,e.gross_paise FROM instrument i "
        "JOIN cash_event e ON i.id=e.instrument_id WHERE i.owner_id=? AND NOT i.archived "
        "AND LOWER(i.kind) IN ('subscription','ott subscription','mobile recharge','gadget recharge','broadband') AND e.cancelled_at IS NULL AND e.due_on>=? ORDER BY e.due_on,e.id",
        (owner,day.isoformat())).mappings():
        groups[row["label"].strip().casefold()].append(dict(row))
    result = []
    for rows in groups.values():
        if len({r["id"] for r in rows})<2:
            continue
        revision = digest(rows)
        iid = rows[0]["id"]
        if not db.exec_driver_sql("SELECT 1 FROM finding_snooze WHERE instrument_id=? AND revision=? AND until_day>?",
                                  (iid,revision,day.isoformat())).first():
            result.append(dict(instrument=iid, label=rows[0]["label"], due=rows[0]["due_on"], revision=revision))
    return result


def policies(db, owner):
    result = []
    for key, details in db.exec_driver_sql(
        "SELECT p.instrument_id,p.details FROM document_plan p JOIN instrument i ON i.id=p.instrument_id "
        "WHERE i.owner_id=? AND NOT i.archived", (owner,)):
        plan = json.loads(details)
        if plan["kind"]!="Policy":
            continue
        terms = plan["terms"]
        start = date.fromisoformat(terms["start"])
        end = next(islice(scheduled_dates(start,None,date.max,"monthly"),terms["months"],None))
        result.append(dict(id=key,label=plan["label"],person=terms.get("insured"),clause=terms.get("clause"),
                           page=terms.get("page"),start=str(start),end=str(end),last=plan["last_due"],
                           payments=plan["count"],total=plan["total"]))
    comparisons = []
    for a,b in combinations(result,2):
        if a["id"]==b["id"] or not a["person"] or a["person"].casefold()!=(b["person"] or "").casefold():
            continue
        start,end = max(a["start"],b["start"]),min(a["end"],b["end"])
        status = "Potential overlap" if start<end else "Possible gap" if start>end else "Adjacent terms"
        comparisons.append(f"{a['label']} / {b['label']} · {status} · {min(start,end)} to {max(start,end)}")
    return dict(policies=result, comparisons=comparisons)


class Event(BaseModel, extra="forbid"):
    kind: Literal["Education","Raise","Bonus","Marriage","Children","Property","Rent increase","Rental income",
                  "Medical","Maturity","Retirement","Other income","Other expense"]
    day: date
    amount: PositiveMoney
    monthly: bool = False


class Scenario(BaseModel, extra="forbid"):
    events: list[Event] = Field(default_factory=list,max_length=50)
    pause: int = Field(0,ge=0,le=12)
    loan: str | None = None
    reset: date | None = None
    rate: Rate | None = None
    prepay: Money = 0
    fee: Money | None = None
    refinance_fee: Money | None = None
    refinance_rate: Rate | None = None
    reserve: Money = 0


def simulate(db, owner, today, body):
    if not body.loan and any(v is not None for v in (body.reset, body.rate, body.refinance_rate, body.refinance_fee)):
        raise HTTPException(422)
    if body.refinance_fee is not None and body.refinance_rate is None:
        raise HTTPException(422)
    end = today+timedelta(days=366)
    forecast = make_forecast(db,owner,today,366)
    opening = forecast["starting_cash_paise"]
    baseline = {r["date"]:r["cash_change_paise"] for r in forecast["series"]}
    overlay = baseline.copy()
    def add(day, amount):
        overlay[str(day)] = overlay.get(str(day),0)+amount
    if body.pause:
        salaries = set(db.exec_driver_sql("SELECT id FROM instrument WHERE owner_id=? AND kind='Salary'",(owner,)).scalars())
        resume = next(islice(scheduled_dates(today,None,end,"monthly"),body.pause,None))
        for r in forecast["series"]:
            for event in r["events"]:
                if event["instrument_id"] in salaries and event["kind"]=="earned_income" and r["date"]<str(resume):
                    add(r["date"],-event["cash_paise"])
    for event in body.events:
        if not today<=event.day<=end:
            raise HTTPException(422)
        incoming = event.kind in ("Raise","Bonus","Rental income","Maturity","Other income")
        for d in scheduled_dates(event.day,None,end if event.monthly else event.day,"monthly"):
            add(d,event.amount if incoming else -event.amount)
    alternatives = []
    if body.loan:
        item = owned_instrument(db,owner,body.loan)
        if item["archived"] or item["category"]!="liability" or body.rate is None or not body.reset or not today<=body.reset<=end:
            raise HTTPException(422)
        rows = db.exec_driver_sql(
            "SELECT due_on,gross_paise FROM cash_event WHERE instrument_id=? AND kind='debt_payment' "
            "AND cancelled_at IS NULL AND due_on>=? ORDER BY due_on",(body.loan,str(body.reset))).all()
        if (not rows or len(rows)>600 or db.exec_driver_sql(
            "SELECT 1 FROM cash_settlement s JOIN cash_event e ON e.id=s.event_id WHERE e.instrument_id=? "
            "AND e.kind='debt_payment' AND e.due_on>=?", (body.loan,str(body.reset))).first()):
            raise HTTPException(409)
        raw = db.exec_driver_sql("SELECT terms FROM loan_schedule_revision WHERE instrument_id=? "
                                 "AND status='confirmed' ORDER BY id DESC LIMIT 1",(body.loan,)).scalar()
        plan = json.loads(raw).get("plan") if raw else None
        if not plan or body.reset < date.fromisoformat(plan["effective_on"]):
            raise HTTPException(409)
        from decimal import Decimal, ROUND_HALF_UP
        principal = plan["principal"]
        for amount, in db.exec_driver_sql(
            "SELECT gross_paise FROM cash_event WHERE instrument_id=? AND kind='debt_payment' AND cancelled_at IS NULL "
            "AND due_on>=? AND due_on<? ORDER BY due_on",(body.loan,plan["first_due"],str(body.reset))):
            interest = int((principal*Decimal(plan["percent"])/1200).quantize(Decimal(1),rounding=ROUND_HALF_UP))
            principal += interest-amount
        if not 0<=body.prepay<principal:
            raise HTTPException(422)
        alternatives.append(dict(name="Contract",interest=sum(r[1] for r in rows)-principal,last=rows[-1][0],
                                 schedule=[tuple(r) for r in rows],cost=sum(r[1] for r in rows)-principal))
        options = [("Change EMI",body.rate,"emi",0),("Change tenure",body.rate,"tenure",0)]
        if body.prepay:
            options.append(("Prepay",body.rate,"emi",body.prepay))
        if body.refinance_rate is not None:
            options.append(("Refinance",body.refinance_rate,"emi",0))
        for name, rate, treatment, reduction in options:
            terms = LoanRate(product=item["kind"],jurisdiction="IN",mode="fixed",as_of=body.reset,
                contracted_percent=rate,outstanding_paise=principal-reduction,remaining_months=len(rows),
                contracted_emi_paise=rows[0][1],repayment_treatment=treatment)
            result = repayment_preview(terms,dict(status="contracted",annual_percent=rate))
            if result["status"]!="illustrative":
                alternatives.append(dict(name=name,error=result["status"]))
                continue
            dates = list(islice(scheduled_dates(date.fromisoformat(rows[0][0]),None,date.max,"monthly"),result["months"]))
            schedule = [(d,result["final_emi_paise"] if d==dates[-1] else result["emi_paise"]) for d in dates]
            charge = body.fee if name=="Prepay" else body.refinance_fee if name=="Refinance" else 0
            alternatives.append(dict(name=name,interest=result["interest_paise"],last=dates[-1],schedule=schedule,
                                     cost=None if charge is None else result["interest_paise"]+charge))
            if name=="Change EMI":
                for d,amount in rows:
                    if d<=str(end):
                        add(d,amount)
                for d,amount in schedule:
                    if d<=end:
                        add(d,-amount)
    def summarize(moves):
        cash = minimum = opening
        gap = None
        if cash is not None:
            for d in sorted(set(moves)|{str(today)}):
                cash += moves.get(d,0)
                minimum = min(minimum,cash)
                if gap is None and cash<0:
                    gap = d
        return dict(minimum=minimum,gap=gap,closing=cash)
    after = None if opening is None or body.fee is None else opening-body.prepay-body.fee
    eligible = [r for r in alternatives[1:] if r.get("cost") is not None]
    best = None
    if eligible and len(eligible)==len(alternatives)-1 and after is not None and after>=body.reserve and (
            body.refinance_rate is None or body.refinance_fee is not None and opening-body.refinance_fee>=body.reserve):
        best = min(eligible,key=lambda r:r["cost"])["name"]
    return dict(baseline=summarize(baseline),scenario=summarize(overlay),loans=alternatives,after=after,
                reserve=body.reserve,best=best,missing=[r["label"] for r in forecast["missing_inputs"]])


class Snooze(BaseModel):
    revision: str


def router(engine, identity, clock, origin):
    api = APIRouter(prefix="/api/v1/planning",tags=["Planning"])
    writer = mutation_identity(identity,origin)
    def today():
        return datetime.fromtimestamp(clock(),UTC).date()

    @api.get("/report",response_model=dict)
    def report(family: str | None=None, preview: str | None=None,user=Depends(identity)):
        actor,day = user["id"],today()
        with engine.connect() as db:
            begin_snapshot(db)
            if family:
                shared = family_report(db,family_scope(db,family,actor),actor,day,90)
                data = {k:shared[k] for k in ("as_of","positions","current","goals","bills","recorded_activity")}
            else:
                data = personal(db,actor,day)
        token = digest([actor,user["csrf_token"],family,data])
        if preview is not None and token!=preview:
            raise HTTPException(409)
        return dict(preview=token,data=data)

    @api.get("/review",response_model=dict)
    def review(user=Depends(identity)):
        with engine.connect() as db:
            begin_snapshot(db)
            return dict(**policies(db,user["id"]),duplicates=duplicates(db,user["id"],today()))

    @api.post("/snooze",response_model=dict)
    def snooze(body:Snooze,user=Depends(writer)):
        with locked_write(engine) as db:
            match = next((r for r in duplicates(db,user["id"],today()) if r["revision"]==body.revision),None)
            if not match:
                raise HTTPException(409)
            db.exec_driver_sql("INSERT INTO finding_snooze VALUES (?,?,?) ON CONFLICT(instrument_id) DO UPDATE "
                               "SET revision=excluded.revision,until_day=excluded.until_day",
                               (match["instrument"],body.revision,str(today()+timedelta(days=7))))
        return {"saved":True}

    @api.post("/simulate",response_model=dict)
    def scenario(body:Scenario,user=Depends(writer)):
        with engine.connect() as db:
            begin_snapshot(db)
            return simulate(db,user["id"],today(),body)
    return api
