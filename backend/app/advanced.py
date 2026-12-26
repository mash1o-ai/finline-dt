"""Private emergency instructions and illustrative salary-only calculations."""
from datetime import UTC, datetime
from decimal import Decimal as D, ROUND_HALF_UP

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .families import locked_write, mutation_identity
from .inventory import owned_instrument
from .storage import begin_snapshot


class Check(BaseModel):
    instrument: str
    nominee: bool
    revoke_only: bool = False
    instruction: str = Field(max_length=500)
    recipient: str = Field(default="", max_length=100)


class Range(BaseModel):
    inflation: int = Field(ge=-1000, le=3000)
    growth: int = Field(ge=-5000, le=5000)
    returns: int = Field(ge=-5000, le=5000)


class Outlook(BaseModel):
    opening: int = Field(ge=-10**12, le=10**12)
    income: int = Field(ge=0, le=10**12)
    expense: int = Field(ge=0, le=10**12)
    low: Range
    central: Range
    high: Range


def project(body):
    rows = []
    for name in ("low","central","high"):
        rates = getattr(body,name)
        cash, income, expense = map(D,(body.opening,body.income,body.expense))
        prices = D(1)
        for year in range(1,31):
            cash += max(cash,D(0))*rates.returns/10000 + income - expense
            prices *= 1+D(rates.inflation)/10000
            income *= 1+D(rates.growth)/10000
            expense *= 1+D(rates.inflation)/10000
            if year in (1,3,5,10,20,30):
                rows.append(dict(name=name,year=year,nominal=str(round(cash)),real=str(round(cash/prices))))
    return rows


class Salary(BaseModel):
    year: str
    payroll: int = Field(ge=0, le=100000000)
    form16: int = Field(ge=0, le=100000000)
    tds: int = Field(ge=0, le=100000000)
    certificate_tds: int = Field(ge=0, le=100000000)
    deduction: int = Field(ge=0, le=150000)
    evidence: str = ""
    proof: bool
    eligible: bool


def compare(s):
    missing = []
    if s.year != "2025-26":
        missing.append("Unsupported financial year")
    if not s.eligible or s.payroll > 5000000:
        missing.append("Outside the salary-only assumptions")
    if s.form16 != s.payroll or s.tds != s.certificate_tds or s.tds > s.payroll:
        missing.append("Reconcile payroll and TDS with Form 16")
    if s.deduction and not s.proof:
        missing.append("Verify the 80C proof")
    if missing:
        return dict(missing=missing)
    results = []
    for name, allowance, bounds, rates, rebate in (
        ("Old", 50000+s.deduction, [0,250000,500000,1000000], [0,5,20,30], 500000),
        ("New", 75000, list(range(0,2400001,400000)), [0,5,10,15,20,25,30], 1200000)):
        taxable = max(0, s.payroll-allowance)
        taxable = (taxable+5)//10*10
        tax = sum(D(max(0,min(taxable,end)-start))*rate/100
                  for start,end,rate in zip(bounds,bounds[1:]+[5000000],rates))
        if taxable <= rebate:
            tax = D(0)
        elif name == "New":
            tax = min(tax, D(taxable-rebate))
        total = int((tax*D("1.04")/10).quantize(D(1), rounding=ROUND_HALF_UP))*10
        results.append(dict(name=name,taxable=taxable,tax=total,balance=total-s.tds))
    return dict(version="IN-FY25-26-salary-v1", inputs=s.model_dump(), results=results)


def router(engine, identity, clock, origin):
    api = APIRouter(prefix="/api/v1/planning", tags=["Planning"])
    writer = mutation_identity(identity, origin)

    @api.post("/range-preview", response_model=list[dict])
    def outlook(body: Outlook, user=Depends(writer)):
        return project(body)

    @api.post("/tax-preview", response_model=dict)
    def tax(body: Salary, user=Depends(writer)):
        if body.deduction:
            with engine.connect() as db:
                proof = db.exec_driver_sql(
                    "SELECT d.id FROM instrument_document d JOIN instrument i ON d.instrument_id=i.id "
                    "WHERE i.owner_id=? AND d.id=? AND d.state<>'rejected' AND NOT i.archived",
                    (user["id"], body.evidence)).first()
                if not proof:
                    body.proof = False
        return compare(body)

    @api.get("/emergency", response_model=dict)
    def checklist(user=Depends(identity)):
        with engine.connect() as db:
            begin_snapshot(db)
            own = db.exec_driver_sql(
                "SELECT i.id,i.label,c.nominee,c.instruction,c.verified,a.username AS recipient "
                "FROM instrument i LEFT JOIN emergency_check c ON c.instrument_id=i.id "
                "LEFT JOIN instruction_grant g ON g.instrument_id=i.id LEFT JOIN account a ON a.id=g.recipient "
                "WHERE i.owner_id=? AND NOT i.archived ORDER BY i.label,i.id", (user["id"],))
            incoming = db.exec_driver_sql(
                "SELECT a.username,c.instruction FROM instruction_grant g "
                "JOIN emergency_check c ON c.instrument_id=g.instrument_id "
                "JOIN instrument i ON i.id=c.instrument_id JOIN account a ON a.id=i.owner_id "
                "WHERE g.recipient=? AND NOT i.archived", (user["id"],))
            return dict(items=[dict(r) for r in own.mappings()], received=[dict(r) for r in incoming.mappings()])

    @api.post("/emergency", response_model=dict)
    def verify(body: Check, user=Depends(writer)):
        with locked_write(engine) as db:
            if owned_instrument(db,user["id"],body.instrument)["archived"]:
                raise HTTPException(409)
            db.exec_driver_sql("DELETE FROM instruction_grant WHERE instrument_id=?", (body.instrument,))
            if body.revoke_only:
                return dict(saved=True)
            day = datetime.fromtimestamp(clock(),UTC).date().isoformat()
            db.exec_driver_sql(
                "INSERT INTO emergency_check(instrument_id,nominee,instruction,verified) VALUES (?,?,?,?) "
                "ON CONFLICT(instrument_id) DO UPDATE SET nominee=excluded.nominee,"
                "instruction=excluded.instruction,verified=excluded.verified",
                (body.instrument,int(body.nominee),body.instruction.strip(),day))
            if body.recipient:
                dest = db.exec_driver_sql(
                    "SELECT id FROM account WHERE username=? AND id<>? AND id NOT IN (SELECT account_id FROM former_member)",
                    (body.recipient.casefold(),user["id"])).scalar()
                if not dest or not body.instruction.strip():
                    raise HTTPException(422)
                db.exec_driver_sql("INSERT INTO instruction_grant(instrument_id,recipient) VALUES (?,?)",
                                   (body.instrument,dest))
        return dict(saved=True)
    return api
