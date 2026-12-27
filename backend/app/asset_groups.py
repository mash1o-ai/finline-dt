"""Private asset group views. Each part keeps its own ledger and grants."""
from collections import defaultdict
from datetime import date
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel

from .insurance import POLICY_KINDS, PolicyKind
from .inventory import Label, PositiveMoney, owned_instrument


class Expense(BaseModel, extra="forbid"):
    kind: PolicyKind | Literal["Maintenance", "Planned work", "Other cost"]
    label: Label
    amount_paise: PositiveMoney
    starts_on: date
    frequency: Literal["once", "weekly", "monthly", "yearly"]
    estimated: bool


def check_asset(db, owner, asset_id):
    asset = owned_instrument(db, owner, asset_id)
    if asset["archived"] or asset["category"] not in {"asset", "investment"}:
        raise HTTPException(409)


def attach(db, owner, asset_id, part_id, remove=False):
    check_asset(db, owner, asset_id)
    part = owned_instrument(db, owner, part_id)
    if remove:
        if not db.exec_driver_sql("DELETE FROM asset_part WHERE asset_id=? AND part_id=?",
                                  (asset_id, part_id)).rowcount:
            raise HTTPException(409)
        return
    if part["archived"] or part["category"] not in {"bill", "insurance", "liability", "income", "goal"}:
        raise HTTPException(409)
    if db.exec_driver_sql("SELECT 1 FROM asset_part WHERE part_id=?", (part_id,)).first():
        raise HTTPException(409)
    db.exec_driver_sql("INSERT INTO asset_part (asset_id,part_id) VALUES (?,?)", (asset_id, part_id))


def groups(db, owner, items):
    members = defaultdict(list)
    active = {i["id"]: i for i in items}
    for root, child in db.exec_driver_sql(
        "SELECT g.asset_id,g.part_id FROM asset_part g JOIN instrument a ON a.id=g.asset_id "
        "JOIN instrument p ON p.id=g.part_id WHERE a.owner_id=? AND p.owner_id=?", (owner, owner)):
        if root in active and child in active:
            members[root].append(child)
    result = []
    for key, item in active.items():
        if item["category"] not in {"asset", "investment"}:
            continue
        balances = [active[c]["amount_paise"] for c in members[key] if active[c]["category"] == "liability"]
        debt = None if None in balances else sum(balances)
        value = item["amount_paise"]
        result.append(dict(asset_id=key, part_ids=sorted(members[key]), debt_paise=debt,
                           equity_paise=None if value is None or debt is None else value-debt))
    return result


def expense(db, owner, asset_id, body, today):
    check_asset(db, owner, asset_id)
    if body.starts_on < today:
        raise HTTPException(422)
    if db.exec_driver_sql("SELECT 1 FROM asset_part g JOIN instrument p ON p.id=g.part_id "
                          "WHERE g.asset_id=? AND NOT p.archived AND lower(p.label)=lower(?)",
                          (asset_id, body.label)).first():
        raise HTTPException(409)
    iid = uuid4().hex
    category = "insurance" if body.kind in POLICY_KINDS else "bill"
    db.exec_driver_sql("INSERT INTO instrument (id,owner_id,label,category,kind,notes) VALUES (?,?,?,?,?,'')",
                       (iid, owner, body.label, category, body.kind))
    attach(db, owner, asset_id, iid)
    values = (uuid4().hex, iid, body.label, body.amount_paise, "estimated" if body.estimated else "confirmed",
              body.starts_on.isoformat())
    if body.frequency == "once":
        db.exec_driver_sql("INSERT INTO cash_event (id,instrument_id,label,kind,gross_paise,credit_paise,certainty,due_on) "
                           "VALUES (?,?,?,'bill',?,0,?,?)", values)
    else:
        db.exec_driver_sql("INSERT INTO commitment (id,instrument_id,label,kind,gross_paise,credit_paise,certainty,starts_on,frequency) "
                           "VALUES (?,?,?,'bill',?,0,?,?,?)", (*values, body.frequency))
    return iid
