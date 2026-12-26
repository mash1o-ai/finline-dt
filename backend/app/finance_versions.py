"""Private reset snapshots. Family permissions, exports and sessions are never restored."""
import json
from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel

from .local_vectors import vectors
from .families import locked_write

WINDOW = 30 * 86400
ITEMS = "SELECT id FROM instrument WHERE owner_id=?"
EVENTS = f"SELECT id FROM cash_event WHERE instrument_id IN ({ITEMS})"
DOCS = f"SELECT id FROM instrument_document WHERE instrument_id IN ({ITEMS})"
# Parent tables come first. Only the document content column needs binary storage.
SOURCES = {
    "instrument": "owner_id=?",
    "calculation_rule": "owner_id=?",
    "asset_part": f"asset_id IN ({ITEMS})",
    **{table: f"instrument_id IN ({ITEMS})" for table in (
        "valuation", "commitment", "cash_event", "loan_schedule_revision", "holding_snapshot",
        "instrument_document", "document_plan", "card_offer", "listing_binding", "quote_observation")},
    "document_passage": f"document_id IN ({DOCS})",
    "cash_settlement": f"event_id IN ({EVENTS})",
    "reminder_dismissal": f"event_id IN ({EVENTS})",
    "payroll_component": f"event_id IN ({EVENTS})",
    "bank_credit": f"account_id IN ({ITEMS})",
    "entry_batch": f"instrument_id IN ({ITEMS})",
    "finding_snooze": f"instrument_id IN ({ITEMS})",
    "emergency_check": f"instrument_id IN ({ITEMS})",
    "income_assignment": f"bill_id IN ({EVENTS})",
}


class Version(BaseModel):
    id: str
    created: int
    expires: int
    records: int
    documents: int
    rules: int


def available(db, owner, now):
    return [Version(**row) for row in db.exec_driver_sql(
        "SELECT id,created,expires,records,documents,rules FROM finance_version "
        "WHERE owner_id=? AND expires>? ORDER BY created DESC,id", (owner, now)).mappings()]


def prune_versions(engine, now):
    with locked_write(engine) as db:
        db.exec_driver_sql("DELETE FROM finance_version WHERE expires<=?", (now,))


def archive(db, owner, now, state):
    version = uuid4().hex
    db.exec_driver_sql(
        "INSERT INTO finance_version (id,owner_id,created,expires,records,documents,rules) VALUES (?,?,?,?,?,?,?)",
        (version, owner, now, now + WINDOW, state.records, state.documents, state.rules))
    ordinal = 0
    for table, predicate in SOURCES.items():
        order = " ORDER BY id" if table in ("valuation", "loan_schedule_revision") else ""
        for row in db.exec_driver_sql(f"SELECT * FROM {table} WHERE {predicate}{order}", (owner,)).mappings():
            fields = dict(row)
            content = fields.pop("content") if table == "instrument_document" else None
            db.exec_driver_sql(
                "INSERT INTO finance_version_row (version_id,ordinal,source_table,fields,attachment) VALUES (?,?,?,?,?)",
                (version, ordinal, table, json.dumps(fields), content))
            ordinal += 1


def restore(db, owner, version, now):
    if not db.exec_driver_sql("SELECT id FROM finance_version WHERE id=? AND owner_id=? AND expires>?",
                              (version, owner, now)).first():
        raise HTTPException(404)
    columns = {}
    references = []
    valuations = {}
    for table, payload, attachment in db.exec_driver_sql(
        "SELECT source_table,fields,attachment FROM finance_version_row WHERE version_id=? ORDER BY ordinal",
        (version,)):
        if table not in SOURCES:
            raise HTTPException(409)
        if table not in columns:
            columns[table] = set(db.exec_driver_sql(f"SELECT * FROM {table} WHERE 1=0").keys())
        fields = json.loads(payload)
        if table == "document_passage" and "vectors" not in fields:
            fields["vectors"] = json.dumps(vectors(json.loads(fields["sections"])))
        if table == "instrument_document":
            fields["content"] = attachment
        if not fields.keys() <= columns[table] or fields.get("owner_id", owner) != owner:
            raise HTTPException(409)
        if table == "instrument" and fields["related_id"]:
            references.append((fields["related_id"], fields["id"]))
            fields["related_id"] = None
        if table in ("instrument", "cash_event"):
            fields["revision"] += 1
        # Integer IDs can be reused by other accounts while the ledger is empty.
        if table in ("valuation", "loan_schedule_revision"):
            old_id = fields.pop("id")
        if table == "listing_binding" and fields["valuation_id"] is not None:
            fields["valuation_id"] = valuations.get(fields["valuation_id"])
        names = ",".join(fields)
        placeholders = ",".join("?" for _ in fields)
        returning = " RETURNING id" if table == "valuation" else ""
        result = db.exec_driver_sql(f"INSERT INTO {table} ({names}) VALUES ({placeholders}){returning}",
                                    tuple(fields.values()))
        if table == "valuation":
            valuations[old_id] = result.scalar_one()
    for target, item in references:
        db.exec_driver_sql("UPDATE instrument SET related_id=? WHERE id=? AND owner_id=?", (target, item, owner))
