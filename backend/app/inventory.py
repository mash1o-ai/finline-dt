"""Private inventory, manually dated cash activity and explicit read-only grants."""

from collections import defaultdict
from datetime import UTC, date, datetime
from typing import Annotated, Literal
import json
from uuid import NAMESPACE_URL, uuid4, uuid5

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from pydantic import BaseModel, Field, StringConstraints, model_validator

from .storage import begin_snapshot
from .families import family_scope, locked_write, mutation_identity

Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Money = Annotated[int, Field(strict=True, ge=0, le=1_000_000_000_000_000)]
PositiveMoney = Annotated[int, Field(strict=True, gt=0, le=1_000_000_000_000_000)]
Revision = Annotated[int, Field(strict=True, ge=1)]
Category = Literal["account", "investment", "asset", "liability", "insurance", "bill", "income", "goal", "custom"]
EventKind = Literal[
    "earned_income", "passive_income", "refund", "other_receipt", "transfer_in", "loan_proceeds",
    "asset_sale", "fd_maturity", "chit_payout", "bill", "investment_contribution", "chit_instalment",
    "goal_contribution", "debt_payment", "transfer_out",
]
INFLOWS = {
    "earned_income", "passive_income", "refund", "other_receipt", "transfer_in", "loan_proceeds",
    "asset_sale", "fd_maturity", "chit_payout",
}
PAYOUTS = {"fd_maturity", "chit_payout"}
FUNDING_EXCLUSIONS = {"transfer_in", "loan_proceeds"}


BALANCE_STALE_DAYS = 90


def cash_creation_id(operation, owner, instrument_id, key):
    if key is None:
        return uuid4().hex
    return uuid5(NAMESPACE_URL, json.dumps(["finlife", operation, owner, instrument_id, key])).hex


def guided_cash_exists(connection, instrument_id, kind, due):
    return connection.exec_driver_sql(
        "SELECT 1 FROM cash_event WHERE instrument_id = ? AND kind = ? AND due_on IS NOT DISTINCT FROM ? "
        "AND cancelled_at IS NULL LIMIT 1", (instrument_id, kind, due),
    ).first() is not None


class InstrumentInput(BaseModel):
    label: Label
    category: Category
    kind: Label
    notes: str = Field(default="", max_length=2000)
    related_id: str | None = None
    target_paise: Money | None = None
    target_date: date | None = None
    credit_limit_paise: Money | None = None
    minimum_due_paise: Money | None = None
    rate_type: Literal["fixed", "floating", "hybrid"] | None = None
    next_reset_on: date | None = None
    matures_on: date | None = None
    cost_basis_paise: Money | None = None

    @model_validator(mode="after")
    def valid_target(self):
        if self.category != "goal" and (self.target_paise is not None or self.target_date is not None):
            raise ValueError("Targets belong to goals")
        if self.category != "liability" and any(value is not None for value in (
            self.credit_limit_paise, self.minimum_due_paise, self.rate_type, self.next_reset_on,
        )):
            raise ValueError("Credit and rate terms belong to liabilities")
        if self.category != "investment" and self.cost_basis_paise is not None:
            raise ValueError("Cost basis belongs to investments")
        return self


class InstrumentEdit(InstrumentInput):
    revision: Revision
    archived: bool = False


class ValuationInput(BaseModel):
    observed_on: date
    amount_paise: Money | None


class ValuationWrite(ValuationInput):
    expected: ValuationInput | None = None
    expected_revision: Revision | None = None


class InstrumentCreate(InstrumentInput):
    asset_id: str | None = None
    source_document: str | None = None
    initial_valuation: ValuationInput | None = None


class SharedItem(BaseModel):
    label: str
    category: Category
    amount_paise: int | None
    observed_on: date | None


class InstrumentView(InstrumentInput):
    id: str
    revision: int
    archived: bool
    amount_paise: int | None
    observed_on: date | None


class CashEventInput(BaseModel):
    label: Label
    kind: EventKind
    due_on: date | None = None
    gross_paise: Money | None = None
    credit_paise: Money = 0
    expected_interest_paise: Money | None = None
    certainty: Literal["estimated", "confirmed"] = "estimated"

    @model_validator(mode="after")
    def valid_credit(self):
        if self.credit_paise and (self.kind != "chit_instalment" or
                                  self.gross_paise is None or self.credit_paise > self.gross_paise):
            raise ValueError("A chit credit needs a known gross amount that covers it")
        if self.expected_interest_paise is not None and (self.kind not in PAYOUTS or
                self.gross_paise is None or self.expected_interest_paise > self.gross_paise):
            raise ValueError("Expected interest requires a payout with a known total")
        return self


class CashEventEdit(CashEventInput):
    revision: Revision


class SettlementInput(BaseModel):
    revision: Revision
    settled_on: date
    amount_paise: PositiveMoney
    interest_paise: Money | None = None
    principal_paise: Money | None = None

    @model_validator(mode="after")
    def valid_split(self):
        split = (self.interest_paise, self.principal_paise)
        if split != (None, None) and (None in split or sum(split) != self.amount_paise):
            raise ValueError("Both payout components must add up to the amount received")
        return self


class FundingInput(BaseModel):
    settlement_id: str
    bill_id: str


INSTRUMENTS = """
SELECT i.*, v.amount_paise, v.observed_on
FROM instrument i LEFT JOIN valuation v ON v.id = (
    SELECT id FROM valuation WHERE instrument_id = i.id AND observed_on <= ?
    ORDER BY observed_on DESC, id DESC LIMIT 1
)
"""
EVENTS = """
SELECT e.* FROM cash_event e JOIN instrument i ON i.id = e.instrument_id
WHERE i.owner_id = ?
"""


ACTIVE_GRANT_JOINS = (
    " JOIN instrument_grant g ON g.instrument_id = i.id "
    "JOIN family_membership m ON m.family_id = g.family_id AND m.account_id = i.owner_id "
)
ACTIVE_GRANT_FILTER = (
    "g.family_id = ? AND g.revoked_at IS NULL AND NOT i.archived "
    "AND m.departed_at IS NULL AND m.invitation_id IS NOT DISTINCT FROM g.membership_invitation_id"
)


def authorized_shared_items(connection, family_id, as_of):
    return connection.exec_driver_sql(
        INSTRUMENTS + ACTIVE_GRANT_JOINS + " WHERE " + ACTIVE_GRANT_FILTER + " ORDER BY i.label, i.id",
        (as_of, family_id),
    ).mappings().all()


def owned_instrument(connection, account_id, instrument_id):
    item = connection.exec_driver_sql(
        "SELECT * FROM instrument WHERE owner_id = ? AND id = ?", (account_id, instrument_id),
    ).mappings().first()
    if item is None:
        raise HTTPException(404)
    return item


def owned_event(connection, account_id, event_id):
    event = connection.exec_driver_sql(EVENTS + " AND e.id = ?", (account_id, event_id)).mappings().first()
    if event is None:
        raise HTTPException(404)
    return event


def projection(row):
    return SharedItem(**row)


def net_due(event):
    gross = event["gross_paise"]
    return None if gross is None else gross - event["credit_paise"]


def event_view(connection, event, as_of):
    settlements = connection.exec_driver_sql(
        "SELECT id, settled_on, amount_paise, interest_paise, principal_paise FROM cash_settlement "
        "WHERE event_id = ? AND settled_on <= ? ORDER BY settled_on, id",
        (event["id"], as_of),
    ).mappings().all()
    return render_event(event, as_of, settlements)


def event_views(connection, query, parameters, as_of):
    """Fetch the selected events and their dated settlements in one read snapshot."""
    rows = connection.exec_driver_sql(query, parameters).mappings().all()
    settlements = defaultdict(list)
    if rows:
        for payment in connection.exec_driver_sql(
            "SELECT s.event_id, s.id, s.settled_on, s.amount_paise, s.interest_paise, s.principal_paise "
            f"FROM cash_settlement s JOIN ({query}) selected ON selected.id = s.event_id "
            "WHERE s.settled_on <= ? ORDER BY s.settled_on, s.id",
            (*parameters, as_of),
        ).mappings():
            payload = dict(payment)
            settlements[payload.pop("event_id")].append(payload)
    return [render_event(row, as_of, settlements[row["id"]]) for row in rows]


def render_event(event, as_of, settlements):
    actual = sum(row["amount_paise"] for row in settlements)
    due = net_due(event)
    remaining = due - actual if due is not None else None
    cancelled_at = event["cancelled_at"]
    cancelled = cancelled_at is not None and datetime.fromtimestamp(cancelled_at, UTC).date().isoformat() <= as_of
    if cancelled:
        remaining = 0
    overdue = remaining != 0 and event["due_on"] is not None and event["due_on"] < as_of
    return {**event, "direction": "in" if event["kind"] in INFLOWS else "out", "net_paise": due,
            "settled_paise": actual, "remaining_paise": remaining, "overdue": overdue,
            "status": ("cancelled" if cancelled else "settled" if remaining == 0 else "partial" if actual and remaining is not None
                       else "amount_unknown" if due is None else "overdue" if overdue else "expected"),
            "settlements": [dict(row) for row in settlements]}


def inventory_router(engine, identity, clock, preview_origin):
    router = APIRouter(prefix="/api/v1", tags=["Inventory"])
    write_identity = mutation_identity(identity, preview_origin)

    def today():
        return datetime.fromtimestamp(clock(), UTC).date().isoformat()

    def owner_view(connection, actor, item_id, as_of):
        result = connection.exec_driver_sql(
            INSTRUMENTS + " WHERE i.owner_id = ? AND i.id = ?", (as_of, actor, item_id),
        ).mappings().first()
        if result is None:
            raise HTTPException(404)
        return result

    def check_link(connection, actor, related_id, item_id=None):
        if related_id is None:
            return
        if related_id == item_id:
            raise HTTPException(422)
        owned_instrument(connection, actor, related_id)

    @router.get("/instruments", response_model=list[InstrumentView])
    def list_items(as_of: date | None = None, user=Depends(identity)):
        with engine.connect() as connection:
            return connection.exec_driver_sql(
                INSTRUMENTS + " WHERE i.owner_id = ? ORDER BY i.archived, i.label, i.id",
                (as_of.isoformat() if as_of else today(), user["id"]),
            ).mappings().all()

    @router.get("/instruments/{instrument_id}", response_model=InstrumentView)
    def detail(instrument_id: str, as_of: date | None = None, user=Depends(identity)):
        with engine.connect() as connection:
            return owner_view(connection, user["id"], instrument_id, as_of.isoformat() if as_of else today())

    def item_values(body):
        return (body.label, body.category, body.kind, body.notes, body.related_id,
                body.target_paise, *(
                    value.isoformat() if isinstance(value, date) else value for value in (
                        body.target_date, body.credit_limit_paise, body.minimum_due_paise, body.rate_type,
                        body.next_reset_on, body.matures_on, body.cost_basis_paise,
                    )
                ))

    @router.post("/instruments", response_model=InstrumentView, status_code=201)
    def create(body: InstrumentCreate, user=Depends(write_identity)):
        instrument_id = uuid4().hex
        with locked_write(engine) as connection:
            if body.source_document is not None:
                source = connection.exec_driver_sql(
                    "SELECT d.digest FROM instrument_document d JOIN instrument i ON i.id=d.instrument_id "
                    "WHERE d.id=? AND i.owner_id=? AND NOT i.archived", (body.source_document, user["id"])).scalar()
                if not source:
                    raise HTTPException(404)
                name = " ".join(body.label.casefold().split())
                instrument_id = uuid5(NAMESPACE_URL, json.dumps([user["id"], source, name])).hex
                if any(iid == instrument_id or " ".join(label.casefold().split()) == name
                       for iid, label in connection.exec_driver_sql(
                           "SELECT id,label FROM instrument WHERE owner_id=?", (user["id"],))):
                    raise HTTPException(409)
                body.notes = "Reviewed document " + body.source_document
            check_link(connection, user["id"], body.related_id)
            connection.exec_driver_sql(
                "INSERT INTO instrument (id, owner_id, label, category, kind, notes, related_id, "
                "target_paise, target_date, credit_limit_paise, minimum_due_paise, rate_type, next_reset_on, "
                "matures_on, cost_basis_paise) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (instrument_id, user["id"], *item_values(body)),
            )
            if body.asset_id is not None:
                asset_groups.attach(connection, user["id"], body.asset_id, instrument_id)
            if body.initial_valuation is not None:
                initial = body.initial_valuation
                connection.exec_driver_sql(
                    "INSERT INTO valuation (instrument_id, observed_on, amount_paise) VALUES (?, ?, ?)",
                    (instrument_id, initial.observed_on.isoformat(), initial.amount_paise),
                )
            return owner_view(connection, user["id"], instrument_id, today())

    @router.patch("/instruments/{instrument_id}", response_model=InstrumentView)
    def edit(instrument_id: str, body: InstrumentEdit, user=Depends(write_identity)):
        with locked_write(engine) as connection:
            item = owned_instrument(connection, user["id"], instrument_id)
            if item["revision"] != body.revision:
                raise HTTPException(409)
            check_link(connection, user["id"], body.related_id, instrument_id)
            if item["category"] == body.category:
                fields = ("credit_limit_paise", "minimum_due_paise", "rate_type", "next_reset_on",
                          "matures_on", "cost_basis_paise")
                body = body.model_copy(update={key: item[key] for key in fields if key not in body.model_fields_set})
            connection.exec_driver_sql(
                "UPDATE instrument SET label = ?, category = ?, kind = ?, notes = ?, related_id = ?, "
                "target_paise = ?, target_date = ?, credit_limit_paise = ?, minimum_due_paise = ?, rate_type = ?, "
                "next_reset_on = ?, matures_on = ?, cost_basis_paise = ?, archived = ?, revision = revision + 1 WHERE id = ?",
                (*item_values(body), body.archived, instrument_id),
            )
            if body.archived or body.category != item["category"] or body.kind != item["kind"]:
                connection.exec_driver_sql("DELETE FROM instruction_grant WHERE instrument_id=?", (instrument_id,))
                connection.exec_driver_sql("DELETE FROM listing_binding WHERE instrument_id=?", (instrument_id,))
            if body.archived or body.category != item["category"]:
                if body.archived or body.category not in {"asset", "investment"}:
                    connection.exec_driver_sql("DELETE FROM asset_part WHERE asset_id=?", (instrument_id,))
                if body.archived or body.category not in {"bill", "insurance", "income", "goal", "liability"}:
                    connection.exec_driver_sql("DELETE FROM asset_part WHERE part_id=?", (instrument_id,))
                connection.exec_driver_sql("DELETE FROM family_plan_link WHERE instrument_id = ?", (instrument_id,))
            if body.archived:
                connection.exec_driver_sql(
                    "UPDATE instrument_grant SET revoked_at = ? WHERE instrument_id = ? AND revoked_at IS NULL",
                    (int(clock()), instrument_id),
                )
            return owner_view(connection, user["id"], instrument_id, today())

    @router.get("/instruments/{instrument_id}/valuations", response_model=list[ValuationInput])
    def valuations(instrument_id: str, user=Depends(identity)):
        with engine.connect() as connection:
            owned_instrument(connection, user["id"], instrument_id)
            return connection.exec_driver_sql(
                "SELECT observed_on, amount_paise FROM valuation WHERE instrument_id = ? "
                "ORDER BY observed_on DESC, id DESC", (instrument_id,),
            ).mappings().all()

    @router.post("/instruments/{instrument_id}/valuations", response_model=ValuationInput, status_code=201)
    def value(instrument_id: str, body: ValuationWrite, user=Depends(write_identity)):
        with locked_write(engine) as connection:
            current = owner_view(connection, user["id"], instrument_id, today())
            if current["archived"]:
                raise HTTPException(409)
            if body.expected_revision is not None:
                previous = (body.expected.observed_on.isoformat(), body.expected.amount_paise) if body.expected else (None, None)
                if (current["revision"] != body.expected_revision or
                        (current["observed_on"], current["amount_paise"]) != previous or
                        body.observed_on.isoformat() != today()):
                    raise HTTPException(409)
            connection.exec_driver_sql(
                "INSERT INTO valuation (instrument_id, observed_on, amount_paise) VALUES (?, ?, ?)",
                (instrument_id, body.observed_on.isoformat(), body.amount_paise),
            )
        return body

    @router.get("/occurrences")
    @router.get("/inventory/events")
    def calendar(as_of: date | None = None, user=Depends(identity)):
        day = as_of.isoformat() if as_of else today()
        with engine.connect() as connection:
            begin_snapshot(connection)
            return event_views(connection, EVENTS + " ORDER BY e.due_on IS NULL, e.due_on, e.id",
                               (user["id"],), day)

    def event_values(body):
        return (body.label, body.kind, body.due_on.isoformat() if body.due_on else None,
                body.gross_paise, body.credit_paise, body.certainty, body.expected_interest_paise)

    @router.post("/instruments/{instrument_id}/events", status_code=201)
    def create_event(instrument_id: str, body: CashEventInput, prevent_duplicate: bool = False,
                     record_now: bool = False,
                     key: str | None = Header(default=None, alias="Idempotency-Key", min_length=1, max_length=80),
                     user=Depends(write_identity)):
        if record_now and (not key or not body.due_on or body.due_on.isoformat() > today() or
                           not body.gross_paise or body.gross_paise <= body.credit_paise or
                           body.certainty != "confirmed"):
            raise HTTPException(422)
        event_id = cash_creation_id("actual" if record_now else "event", user["id"], instrument_id, key)
        values = event_values(body)
        with locked_write(engine) as connection:
            if owned_instrument(connection, user["id"], instrument_id)["archived"]:
                raise HTTPException(409)
            existing = connection.exec_driver_sql(
                "SELECT label, kind, due_on, gross_paise, credit_paise, certainty, expected_interest_paise "
                "FROM cash_event WHERE id = ? AND instrument_id = ?", (event_id, instrument_id),
            ).first()
            if existing is not None:
                if tuple(existing) != values:
                    raise HTTPException(409)
                return event_view(connection, owned_event(connection, user["id"], event_id), today())
            if prevent_duplicate and guided_cash_exists(connection, instrument_id, body.kind, values[2]):
                raise HTTPException(409)
            connection.exec_driver_sql(
                "INSERT INTO cash_event (id, instrument_id, label, kind, due_on, gross_paise, credit_paise, certainty, expected_interest_paise)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (event_id, instrument_id, *values),
            )
            if record_now:
                # Create the actual and its event in the same transaction. A replay
                # returns above before either insert can run a second time.
                interest = body.expected_interest_paise
                amount = body.gross_paise - body.credit_paise
                connection.exec_driver_sql(
                    "INSERT INTO cash_settlement VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (uuid4().hex, event_id, key, values[2], amount, interest,
                     None if interest is None else amount - interest),
                )
                connection.exec_driver_sql("UPDATE cash_event SET revision = revision + 1 WHERE id = ?", (event_id,))
            return event_view(connection, owned_event(connection, user["id"], event_id), today())

    @router.patch("/inventory/events/{event_id}")
    def edit_event(event_id: str, body: CashEventEdit, user=Depends(write_identity)):
        with locked_write(engine) as connection:
            event = owned_event(connection, user["id"], event_id)
            actual = connection.exec_driver_sql(
                "SELECT coalesce(sum(amount_paise), 0) FROM cash_settlement WHERE event_id = ?", (event_id,),
            ).scalar_one()
            due = body.gross_paise - body.credit_paise if body.gross_paise is not None else None
            if (event["cancelled_at"] is not None or event["revision"] != body.revision
                    or (due is not None and actual > due)):
                raise HTTPException(409)
            if event["kind"] != body.kind and (actual or connection.exec_driver_sql(
                "SELECT 1 FROM income_assignment WHERE bill_id = ? OR income_id = ? LIMIT 1",
                (event_id, event_id),
            ).first()):
                raise HTTPException(409)
            connection.exec_driver_sql(
                "UPDATE cash_event SET label = ?, kind = ?, due_on = ?, gross_paise = ?, "
                "credit_paise = ?, certainty = ?, expected_interest_paise = ?, revision = revision + 1 WHERE id = ?", (*event_values(body), event_id),
            )
            return event_view(connection, owned_event(connection, user["id"], event_id), today())

    @router.post("/occurrences/{event_id}/settlements", status_code=201)
    @router.post("/inventory/events/{event_id}/settlements", status_code=201)
    def settle(event_id: str, body: SettlementInput,
               key: Annotated[Label, Header(alias="Idempotency-Key")], user=Depends(write_identity)):
        values = (body.settled_on.isoformat(), body.amount_paise, body.interest_paise, body.principal_paise)
        with locked_write(engine) as connection:
            event = owned_event(connection, user["id"], event_id)
            previous = connection.exec_driver_sql(
                "SELECT id, settled_on, amount_paise, interest_paise, principal_paise "
                "FROM cash_settlement WHERE event_id = ? AND request_key = ?", (event_id, key),
            ).first()
            if previous:
                if tuple(previous)[1:] != values:
                    raise HTTPException(409)
                return dict(previous._mapping)
            if event["cancelled_at"] is not None:
                raise HTTPException(409)
            if values[0] > today() or (body.interest_paise is not None and event["kind"] not in PAYOUTS):
                raise HTTPException(422)
            actual = connection.exec_driver_sql(
                "SELECT coalesce(sum(amount_paise), 0) FROM cash_settlement WHERE event_id = ?", (event_id,),
            ).scalar_one()
            due = net_due(event)
            if event["revision"] != body.revision or (due is not None and actual + body.amount_paise > due):
                raise HTTPException(409)
            settlement_id = uuid4().hex
            connection.exec_driver_sql(
                "INSERT INTO cash_settlement VALUES (?, ?, ?, ?, ?, ?, ?)",
                (settlement_id, event_id, key, *values),
            )
            connection.exec_driver_sql("UPDATE cash_event SET revision = revision + 1 WHERE id = ?", (event_id,))
            return {"id": settlement_id, **body.model_dump(exclude={"revision"})}

    from . import asset_groups
    from .calendar_planning import materialize, HORIZON_DAYS
    from datetime import timedelta

    @router.post("/assets/{asset_id}/expenses", status_code=201)
    def add_cost(asset_id: str, body: asset_groups.Expense, user=Depends(write_identity)):
        day = date.fromisoformat(today())
        with locked_write(engine) as db:
            iid = asset_groups.expense(db, user["id"], asset_id, body, day)
            if body.frequency != "once":
                materialize(db, user["id"], day + timedelta(days=HORIZON_DAYS))
            return {"id": iid}

    @router.post("/assets/{asset_id}/parts/{part_id}", status_code=204)
    def link_part(asset_id: str, part_id: str, remove: bool = False, user=Depends(write_identity)):
        with locked_write(engine) as db:
            asset_groups.attach(db, user["id"], asset_id, part_id, remove)
        return Response(status_code=204)

    @router.get("/inventory/summary")
    def summary(as_of: date | None = None, user=Depends(identity)):
        day = as_of.isoformat() if as_of else today()
        with engine.connect() as connection:
            begin_snapshot(connection)
            items = connection.exec_driver_sql(
                INSTRUMENTS + " WHERE i.owner_id = ? AND NOT i.archived", (day, user["id"]),
            ).mappings().all()
            components = asset_groups.groups(connection, user["id"], items)
            actuals = connection.exec_driver_sql(
                "SELECT e.instrument_id, e.kind, s.amount_paise, s.interest_paise, s.principal_paise "
                "FROM cash_settlement s JOIN cash_event e ON s.event_id = e.id "
                "JOIN instrument i ON e.instrument_id = i.id WHERE i.owner_id = ? AND s.settled_on <= ?",
                (user["id"], day),
            ).mappings().all()
        assets = [row["amount_paise"] for row in items if row["category"] in {"account", "asset", "investment"}]
        debts = [row["amount_paise"] for row in items if row["category"] == "liability"]
        asset_total = sum(v for v in assets if v is not None)
        debt_total = sum(v for v in debts if v is not None)
        return {"components": components, "as_of": day, "assets_paise": asset_total, "liabilities_paise": debt_total,
                "net_worth_paise": asset_total - debt_total, "missing_assets": assets.count(None),
                "missing_liabilities": debts.count(None),
                "cash_received_paise": sum(r["amount_paise"] for r in actuals if r["kind"] in INFLOWS),
                "earned_income_paise": sum(r["amount_paise"] for r in actuals if r["kind"] == "earned_income"),
                "passive_income_paise": sum(
                    r["amount_paise"] if r["kind"] == "passive_income" else (r["interest_paise"] or 0)
                    for r in actuals if r["kind"] == "passive_income" or r["kind"] in PAYOUTS),
                "refunds_paise": sum(r["amount_paise"] for r in actuals if r["kind"] == "refund"),
                "returned_principal_paise": sum((r["principal_paise"] or 0) for r in actuals),
                "unknown_payout_splits": sum(r["kind"] in PAYOUTS and r["interest_paise"] is None for r in actuals),
                "goals": [{"id": i["id"], "label": i["label"], "target_paise": i["target_paise"],
                           "target_date": i["target_date"], "contributed_paise": sum(
                               r["amount_paise"] for r in actuals
                               if r["instrument_id"] == i["id"] and r["kind"] == "goal_contribution")}
                          for i in items if i["category"] == "goal"]}

    @router.post("/inventory/funding-preview")
    def preview_funding(body: FundingInput, user=Depends(identity)):
        with engine.connect() as connection:
            begin_snapshot(connection)
            bill = owned_event(connection, user["id"], body.bill_id)
            receipt = connection.exec_driver_sql(
                "SELECT s.*, e.kind FROM cash_settlement s JOIN cash_event e ON e.id = s.event_id "
                "JOIN instrument i ON i.id = e.instrument_id WHERE s.id = ? AND i.owner_id = ?",
                (body.settlement_id, user["id"]),
            ).mappings().first()
            if receipt is None:
                raise HTTPException(404)
            if bill["kind"] in INFLOWS or bill["due_on"] is None or net_due(bill) is None:
                raise HTTPException(422)
            remaining = event_view(connection, bill, today())["remaining_paise"]
            eligible = receipt["kind"] in INFLOWS - FUNDING_EXCLUSIONS and receipt["settled_on"] <= bill["due_on"]
            if receipt["kind"] in PAYOUTS:
                available = receipt["interest_paise"] or 0
            else:
                available = receipt["amount_paise"]
            covered = min(remaining, available) if eligible else 0
            return {"bill_id": body.bill_id, "remaining_paise": remaining,
                    "covered_paise": covered, "gap_paise": remaining - covered}

    @router.get("/families/{family_id}/shared-items", response_model=list[SharedItem])
    def shared_items(family_id: str, user=Depends(identity)):
        with engine.connect() as connection:
            begin_snapshot(connection)
            family_scope(connection, family_id, user["id"])
            return [projection(row) for row in authorized_shared_items(connection, family_id, today())]

    def grant_item(connection, family_id, instrument_id, account_id):
        family_scope(connection, family_id, account_id)
        item = owner_view(connection, account_id, instrument_id, today())
        if item["archived"]:
            raise HTTPException(409)
        return projection(item)

    @router.get("/families/{family_id}/grants/{instrument_id}", response_model=SharedItem)
    def share_preview(family_id: str, instrument_id: str, user=Depends(identity)):
        with engine.connect() as connection:
            begin_snapshot(connection)
            return grant_item(connection, family_id, instrument_id, user["id"])

    @router.put("/families/{family_id}/grants/{instrument_id}", response_model=SharedItem)
    def grant(family_id: str, instrument_id: str, body: SharedItem, include_history: bool = False, user=Depends(write_identity)):
        with locked_write(engine) as connection:
            current = grant_item(connection, family_id, instrument_id, user["id"])
            if current != body:
                raise HTTPException(409)
            membership = connection.exec_driver_sql(
                "SELECT invitation_id FROM family_membership WHERE family_id = ? AND account_id = ?",
                (family_id, user["id"]),
            ).scalar_one()
            connection.exec_driver_sql(
                "INSERT INTO instrument_grant (family_id, instrument_id, membership_invitation_id, include_history) "
                "VALUES (?, ?, ?, ?) ON CONFLICT(family_id, instrument_id) DO UPDATE SET "
                "membership_invitation_id = excluded.membership_invitation_id, revoked_at = NULL, "
                "include_history = excluded.include_history",
                (family_id, instrument_id, membership, include_history),
            )
            return current

    @router.delete("/families/{family_id}/grants/{instrument_id}", status_code=204)
    def revoke(family_id: str, instrument_id: str, user=Depends(write_identity)):
        with locked_write(engine) as connection:
            family_scope(connection, family_id, user["id"])
            owned_instrument(connection, user["id"], instrument_id)
            connection.exec_driver_sql(
                "UPDATE instrument_grant SET revoked_at = ? WHERE family_id = ? AND instrument_id = ? ",
                (int(clock()), family_id, instrument_id),
            )
        return Response(status_code=204)

    return router
