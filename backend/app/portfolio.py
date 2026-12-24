"""Preview and atomically reconcile consolidated INR holdings."""
import hashlib
import json
from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel


class Position(BaseModel):
    isin: str
    name: str
    kind: str
    units: str
    amount_paise: int
    page: int
    action: str
    previous: int | None
    previous_units: str | None
    target: str | None


class Review(BaseModel):
    observed_on: str
    rows: list[Position]
    revision: str
    absent: list[str]
    applied: bool


def reconcile(db, actor, day, rows, approval):
    items = db.exec_driver_sql("""
        SELECT i.id,i.label,i.kind,i.category,i.archived,i.revision,v.id AS vid,
               v.observed_on,v.amount_paise,h.isin,h.units,h.amount_paise AS imported_amount,h.observed_on AS imported
        FROM instrument i
        LEFT JOIN holding_snapshot h ON h.instrument_id=i.id AND h.observed_on=(
            SELECT MAX(observed_on) FROM holding_snapshot WHERE instrument_id=i.id)
        LEFT JOIN valuation v ON v.id=(SELECT id FROM valuation WHERE instrument_id=i.id
            ORDER BY observed_on DESC,id DESC LIMIT 1)
        WHERE i.owner_id=? AND (i.category='investment' OR h.isin IS NOT NULL)
        ORDER BY i.id
    """, (actor,)).mappings().all()
    token = hashlib.sha256(json.dumps([actor, day, rows, [dict(i) for i in items]],
                                      default=str).encode()).hexdigest()
    targets = set()
    positions = []
    changes = []
    for row in rows:
        matches = [i for i in items if i["isin"] == row["isin"]]
        if not matches:
            labels = {row["name"].casefold(), row["name"].removesuffix(" " + row["isin"]).casefold()}
            matches = [i for i in items if not i["isin"] and i["label"].strip().casefold() in labels]
        item = matches[0] if matches else None
        key = item["id"] if item else row["name"].casefold()
        if key in targets:
            raise HTTPException(422)
        targets.add(key)
        action = "Create"
        if item:
            if (len(matches) > 1 or item["archived"] or item["category"] != "investment"
                    or item["kind"] != row["kind"]):
                action = "Conflict"
            elif item["observed_on"] and str(item["observed_on"]) > day:
                action = "Older"
            elif item["imported"] == day:
                action = ("Unchanged" if item["units"] == row["units"] and
                          item["imported_amount"] == row["amount_paise"] else "Conflict")
            else:
                action = "Update" if item["isin"] else "Link by name"
        positions.append(Position(**row, action=action, previous=item["amount_paise"] if item else None,
                                  previous_units=item["units"] if item else None,
                                  target=item["label"] if item else None))
        if action in ("Create", "Update", "Link by name"):
            changes.append((item, row))
    seen = {r["isin"] for r in rows}
    absent = [i["label"] for i in items if i["isin"] and i["isin"] not in seen and not i["archived"]]
    if approval:
        if any(p.action == "Conflict" for p in positions) or (changes and approval != token):
            raise HTTPException(409)
        for item, row in changes:
            iid = item["id"] if item else uuid4().hex
            if not item:
                db.exec_driver_sql(
                    "INSERT INTO instrument (id,owner_id,label,category,kind,notes) VALUES (?,?,?,'investment',?,?)",
                    (iid, actor, row["name"], row["kind"], "ISIN " + row["isin"]))
            db.exec_driver_sql(
                "INSERT INTO holding_snapshot (instrument_id,observed_on,isin,units,amount_paise) VALUES (?,?,?,?,?)",
                (iid, day, row["isin"], row["units"], row["amount_paise"]))
            if not item or str(item["observed_on"]) != day or item["amount_paise"] != row["amount_paise"]:
                db.exec_driver_sql("INSERT INTO valuation (instrument_id,observed_on,amount_paise) VALUES (?,?,?)",
                                   (iid, day, row["amount_paise"]))
    return Review(observed_on=day, rows=positions, revision=token, absent=absent, applied=bool(approval))
