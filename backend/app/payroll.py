"""Review salary records in paise. Only take-home pay enters the cash ledger."""
from datetime import date, datetime
from decimal import Decimal
import hashlib
import json
import re
from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict

from .inventory import Money, owned_instrument

PATTERNS = {
    "Net pay": r"net (?:pay|salary|earnings|payable)|take[ -]?home(?: pay)?",
    "Gross pay": r"gross (?:pay|salary|earnings)|total earnings",
    "EPF": r"(?:employee(?:'s)? )?(?:epf|pf|provident fund)(?: employee)?",
    "Employer EPF": r"employer(?:'s)? (?:pf|epf|provident fund)|(?:pf|epf) employer",
    "NPS": r"(?:employee )?(?:nps|national pension (?:system|scheme))(?: employee)?",
    "Employer NPS": r"employer nps|nps employer",
    "Health insurance": r"(?:health|medical|group health) insurance|mediclaim",
    "Life insurance": r"(?:group )?life insurance|lic",
    "Insurance": r"insurance",
    "Income tax": r"income tax|tds|tax deducted at source",
    "Professional tax": r"professional tax|prof tax|pt",
    "Other deductions": r"other deductions?",
    "Basic pay": r"basic(?: pay| salary)?",
    "HRA": r"hra|house rent allowance",
    "Bonus": r"bonus|performance bonus",
}
DEDUCTIONS = {"EPF","NPS","Health insurance","Life insurance","Insurance",
              "Income tax","Professional tax","Other deductions"}
DESTINATIONS = {"Salary":"income","EPF":"investment","NPS":"investment",
                "Insurance":"insurance","Health insurance":"insurance","Life insurance":"insurance"}
TOKEN = re.compile(r"(?P<label>" + "|".join(f"(?:{v})" for v in PATTERNS.values()) +
                   r")(?: contribution| premium)?\s*[:=]?\s*(?:INR|Rs\.?|₹)?\s*"
                   r"(?P<amount>(?:\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})*,\d{3}|\d+)(?:\.\d{1,2})?)", re.I)


class Approval(BaseModel):
    model_config = ConfigDict(extra="forbid")
    paid_on: date
    digest: str
    amounts: dict[str, Money]
    targets: dict[str, str]


class Row(BaseModel):
    label: str
    amount_paise: int | None
    page: int | None
    source: str


class Preview(BaseModel):
    digest: str
    rows: list[Row]
    paid_on: date | None
    applied: bool = False


class Entry(BaseModel):
    instrument_id: str
    salary_id: str
    paid_on: date
    label: str
    amount_paise: int


def analyze(data, extraction):
    found, dates = {}, set()
    for page, lines in enumerate(extraction["pages"], 1):
        for line in lines:
            when = re.fullmatch(r"(?:pay(?:ment)? date|date of payment|paid on)\s*:?\s*(.+)", line, re.I)
            if when:
                for fmt in ("%Y-%m-%d","%d/%m/%Y","%d-%m-%Y","%d %b %Y"):
                    try:
                        dates.add(datetime.strptime(when[1], fmt).date())
                        break
                    except ValueError:
                        continue
            # Only consume complete label/amount pairs. Never mistake a YTD
            # column, an employee identifier or a percentage for current pay.
            remaining = line
            pairs = []
            while remaining and (match := TOKEN.match(remaining)):
                label = next(k for k,v in PATTERNS.items() if re.fullmatch(v, match["label"], re.I))
                amount = int(Decimal(match["amount"].replace(",", ""))*100)
                if amount > 10**15:
                    raise HTTPException(422)
                pairs.append((label, amount))
                remaining = remaining[match.end():].strip(" |")
            if remaining:
                continue
            for label, amount in pairs:
                if label in found:
                    found[label] = Row(label=label, amount_paise=None, page=None,
                                       source="Multiple entries. Check the original and enter the total.")
                else:
                    found[label] = Row(label=label, amount_paise=amount, page=page, source=line)
    return Preview(digest=hashlib.sha256(data).hexdigest(), rows=list(found.values()),
                   paid_on=next(iter(dates)) if len(dates)==1 else None)


def destination(label):
    key = label.removeprefix("Employer ")
    return key if key in DESTINATIONS else "Salary"


def apply(db, actor, preview, body, today):
    amounts = body.amounts
    net = amounts.get("Net pay")
    day = body.paid_on.isoformat()
    if (body.digest != preview.digest or day > today or not net or not amounts.keys() <= PATTERNS.keys()
            or not body.targets.keys() <= DESTINATIONS.keys()):
        raise HTTPException(422)
    if "Gross pay" in amounts and amounts["Gross pay"] != net + sum(amounts.get(k,0) for k in DEDUCTIONS):
        raise HTTPException(422)
    fingerprint = hashlib.sha256(json.dumps(body.model_dump(mode="json"),sort_keys=True).encode()).hexdigest()
    previous = db.exec_driver_sql(
        "SELECT p.approval_hash FROM payroll_component p JOIN instrument i ON i.id=p.instrument_id "
        "WHERE i.owner_id=? AND p.digest=?", (actor, preview.digest)).first()
    if previous:
        if previous[0] != fingerprint:
            raise HTTPException(409)
        return None
    targets = {}
    bank = db.exec_driver_sql(
        "SELECT i.id FROM bank_credit b JOIN cash_event e ON e.id=b.event_id JOIN instrument i ON i.id=e.instrument_id "
        "WHERE i.owner_id=? AND e.due_on=? AND e.gross_paise=? AND e.kind='earned_income' AND e.cancelled_at IS NULL",
        (actor, day, net)).all()
    if len(bank) > 1:
        raise HTTPException(409)
    for kind in sorted({destination(k) for k in amounts}):
        category = DESTINATIONS[kind]
        key = body.targets.get(kind)
        if kind == "Salary" and bank and not key:
            key = bank[0][0]
        if key:
            item = owned_instrument(db, actor, key)
            if item["archived"] or item["category"] != category or (item["kind"] != kind and kind!="Insurance"):
                raise HTTPException(409)
        else:
            key = uuid4().hex
            db.exec_driver_sql("INSERT INTO instrument (id,owner_id,label,category,kind,notes) VALUES (?,?,?,?,?,?)",
                               (key,actor,kind,category,kind,""))
        targets[kind] = key
    salary = targets["Salary"]
    events = db.exec_driver_sql(
        "SELECT e.id,e.instrument_id,e.gross_paise FROM cash_event e JOIN instrument i ON i.id=e.instrument_id "
        "WHERE i.owner_id=? AND e.kind='earned_income' AND e.cancelled_at IS NULL AND e.due_on=? "
        "AND (e.instrument_id=? OR (i.kind='Salary' AND e.gross_paise=?))", (actor,day,salary,net)).all()
    if events:
        if len(events)!=1 or events[0][1:] != (salary,net):
            raise HTTPException(409)
        event = events[0][0]
        paid = db.exec_driver_sql("SELECT sum(amount_paise) FROM cash_settlement WHERE event_id=?", (event,)).scalar()
        if paid and paid != net:
            raise HTTPException(409)
    else:
        event, paid = uuid4().hex, None
        db.exec_driver_sql("INSERT INTO cash_event (id,instrument_id,label,kind,due_on,gross_paise,credit_paise,certainty) "
                           "VALUES (?,?,'Net salary','earned_income',?,?,0,'confirmed')", (event,salary,day,net))
    if db.exec_driver_sql("SELECT 1 FROM payroll_component WHERE event_id=?", (event,)).first():
        raise HTTPException(409)
    if not paid:
        db.exec_driver_sql("INSERT INTO cash_settlement VALUES (?,?,?,?,?,NULL,NULL)",
                           (uuid4().hex,event,uuid4().hex,day,net))
        db.exec_driver_sql("UPDATE cash_event SET revision=revision+1 WHERE id=?", (event,))
    db.exec_driver_sql("INSERT INTO payroll_component (event_id,label,instrument_id,digest,approval_hash,amount_paise) "
                       "VALUES (?,?,?,?,?,?)", [(event,k,targets[destination(k)],preview.digest,fingerprint,v)
                                                for k,v in amounts.items()])
    return salary
