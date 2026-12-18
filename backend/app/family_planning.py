"""Canonical shared records and voluntarily declared funding."""

import json
from collections import defaultdict
from datetime import UTC, date, datetime
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .storage import begin_snapshot
from .families import family_scope, locked_write, mutation_identity
from .inventory import Label, Money, PositiveMoney, Revision, owned_instrument

JOINT = {"asset", "account", "liability"}


class PlanRecord(BaseModel):
    kind: Literal["asset", "account", "liability", "bill", "goal"]
    label: Label
    amount_paise: Money | None = None
    observed_on: date | None = None
    due_on: date | None = None
    payer_id: str | None = None
    joint_record_id: str | None = None

    @model_validator(mode="after")
    def check_fields(self):
        if self.joint_record_id and self.kind != "bill":
            raise ValueError("Only bills may refer to a joint record")
        if self.kind in JOINT:
            if self.due_on or self.payer_id or (self.amount_paise is None) != (self.observed_on is None):
                raise ValueError("A joint balance needs a dated valuation and has no payer")
        elif not self.amount_paise or not self.due_on or self.observed_on or (self.kind == "goal" and self.payer_id):
            raise ValueError("Provide a positive target and due date")
        return self


class PlanEdit(PlanRecord):
    revision: Revision


class Interest(BaseModel):
    share_bps: int = Field(strict=True, ge=0, le=10000)
    can_edit: bool = False


class Link(BaseModel):
    instrument_id: str = Field(min_length=1, max_length=80)


class Pledge(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount_paise: PositiveMoney
    pledged_on: date


class Payment(BaseModel):
    revision: Revision
    amount_paise: PositiveMoney


def plan_record(connection, family_id, record_id):
    row = connection.exec_driver_sql(
        "SELECT * FROM family_plan_record WHERE family_id = ? AND id = ?", (family_id, record_id),
    ).mappings().first()
    if row is None:
        raise HTTPException(404)
    return row


def audit(connection, record_id, actor, clock, action, details):
    connection.exec_driver_sql(
        "INSERT INTO family_plan_history (record_id, actor_id, changed_at, action, details) VALUES (?, ?, ?, ?, ?)",
        (record_id, actor, int(clock()), action, json.dumps(details)),
    )


def store_observation(connection, record_id, body):
    if body.observed_on is not None and body.amount_paise is not None:
        connection.exec_driver_sql(
            "INSERT INTO family_balance_day VALUES (?, ?, ?) ON CONFLICT(record_id, day) "
            "DO UPDATE SET amount_paise = excluded.amount_paise",
            (record_id, body.observed_on.isoformat(), body.amount_paise),
        )


def assemble_plan(connection, family_id, actor, today):
    base = connection.exec_driver_sql(
        "SELECT * FROM family_plan_record WHERE family_id = ? ORDER BY due_on IS NULL, due_on, label, id",
        (family_id,),
    ).mappings().all()
    members = [dict(row) for row in connection.exec_driver_sql(
        "SELECT m.account_id, a.username FROM family_membership m JOIN account a ON m.account_id = a.id "
        "WHERE m.family_id = ? AND m.departed_at IS NULL ORDER BY a.username", (family_id,),
    ).mappings()]
    names = {row["account_id"]: row["username"] for row in members}
    interests = defaultdict(list)
    for row in connection.exec_driver_sql(
        "SELECT p.* FROM family_plan_interest p JOIN family_plan_record r ON p.record_id = r.id "
        "WHERE r.family_id = ? ORDER BY p.account_id", (family_id,),
    ).mappings():
        interests[row["record_id"]].append({**row, "username": names.get(row["account_id"]),
                                            "can_edit": bool(row["can_edit"])})
    contributions = defaultdict(list)
    for row in connection.exec_driver_sql(
        "SELECT c.* FROM family_plan_contribution c JOIN family_plan_record r ON c.record_id = r.id "
        "WHERE r.family_id = ? ORDER BY c.pledged_on, c.id", (family_id,),
    ).mappings():
        contributions[row["record_id"]].append({**row, "username": names.get(row["account_id"])})
    links = defaultdict(int)
    for row in connection.exec_driver_sql(
        "SELECT l.record_id, count(*) AS count FROM family_plan_link l JOIN instrument i ON i.id = l.instrument_id "
        "JOIN family_membership m ON m.family_id = l.family_id AND m.account_id = i.owner_id "
        "WHERE l.family_id = ? AND NOT i.archived AND m.departed_at IS NULL GROUP BY l.record_id", (family_id,),
    ).mappings():
        links[row["record_id"]] = row["count"]
    my_links = defaultdict(list)
    for row in connection.exec_driver_sql(
        "SELECT l.record_id, l.instrument_id FROM family_plan_link l JOIN instrument i ON l.instrument_id = i.id "
        "WHERE l.family_id = ? AND i.owner_id = ? AND NOT i.archived", (family_id, actor),
    ).mappings():
        my_links[row["record_id"]].append(row["instrument_id"])
    records = []
    for row in base:
        record = {**row, "ownership": interests[row["id"]], "linked_count": links[row["id"]],
                  "payer": names.get(row["payer_id"]), "my_links": my_links[row["id"]]}
        if row["kind"] not in JOINT:
            funds = contributions[row["id"]]
            received = sum(c["amount_paise"] for c in funds if c["status"] == "received")
            pledged = sum(c["amount_paise"] for c in funds if c["status"] == "pledged"
                          and today <= c["pledged_on"] <= row["due_on"])
            # Receipts are contributions to the plan; actual payments are a separate record of settlement.
            # Take the larger amount to avoid counting a received contribution again as a payment.
            covered = max(row["paid_paise"], received)
            projected = max(row["paid_paise"], received + pledged)
            record.update(contributions=funds, received_paise=received, eligible_pledged_paise=pledged,
                          received_gap_paise=max(0, row["amount_paise"] - covered),
                          projected_gap_paise=max(0, row["amount_paise"] - projected))
        records.append(record)
    assets = sum(row["amount_paise"] or 0 for row in base if row["kind"] in {"asset", "account"})
    liabilities = sum(row["amount_paise"] or 0 for row in base if row["kind"] == "liability")
    return {"family_id": family_id, "members": members, "records": records, "viewer_id": actor,
            "joint_totals": {"assets_paise": assets, "liabilities_paise": liabilities,
                             "net_worth_paise": assets - liabilities,
                             "missing_count": sum(row["amount_paise"] is None for row in base if row["kind"] in JOINT)}}


def end_planning_membership(connection, family_id, account_id, actor, clock):
    rows = connection.exec_driver_sql(
        "SELECT r.id FROM family_plan_record r WHERE r.family_id = ? AND (r.payer_id = ? "
        "OR EXISTS (SELECT 1 FROM family_plan_interest p WHERE p.record_id = r.id AND p.account_id = ? AND p.can_edit <> 0) "
        "OR EXISTS (SELECT 1 FROM family_plan_contribution c WHERE c.record_id = r.id AND c.account_id = ? AND c.status = 'pledged') "
        "OR EXISTS (SELECT 1 FROM family_plan_link l JOIN instrument i ON l.instrument_id = i.id "
        "WHERE l.record_id = r.id AND i.owner_id = ?))",
        (family_id, account_id, account_id, account_id, account_id),
    ).all()
    connection.exec_driver_sql(
        "UPDATE family_plan_record SET payer_id = NULL, revision = revision + 1 WHERE family_id = ? AND payer_id = ?",
        (family_id, account_id),
    )
    for table, assignments in (("interest", "can_edit = 0"), ("contribution", "status = 'withdrawn'")):
        active = " AND status = 'pledged'" if table == "contribution" else ""
        connection.exec_driver_sql(
            f"UPDATE family_plan_{table} SET {assignments} WHERE account_id = ?{active} "
            "AND record_id IN (SELECT id FROM family_plan_record WHERE family_id = ?)", (account_id, family_id),
        )
    connection.exec_driver_sql(
        "DELETE FROM family_plan_link WHERE family_id = ? AND instrument_id IN (SELECT id FROM instrument WHERE owner_id = ?)",
        (family_id, account_id),
    )
    for row in rows:
        audit(connection, row.id, actor, clock, "member_departed", {"account_id": account_id})


def planning_router(engine, identity, clock, preview_origin):
    router = APIRouter(prefix="/api/v1/families/{family_id}/planning", tags=["Family planning"])
    writer = mutation_identity(identity, preview_origin)

    def today():
        return datetime.fromtimestamp(clock(), UTC).date()

    def check_record(connection, family_id, body, record_id=None):
        if body.payer_id:
            family_scope(connection, family_id, body.payer_id)
        if body.joint_record_id:
            target = plan_record(connection, family_id, body.joint_record_id)
            if target["kind"] not in JOINT:
                raise HTTPException(422)
            duplicate = connection.exec_driver_sql(
                "SELECT 1 FROM family_plan_record WHERE joint_record_id = ? AND due_on = ? AND id IS DISTINCT FROM ?",
                (body.joint_record_id, body.due_on.isoformat(), record_id),
            ).first()
            if duplicate:
                raise HTTPException(409)
        if body.observed_on and body.observed_on > today():
            raise HTTPException(422)

    def write_fields(body):
        return (body.label, body.amount_paise, body.observed_on.isoformat() if body.observed_on else None,
                body.due_on.isoformat() if body.due_on else None, body.payer_id, body.joint_record_id)

    @router.get("")
    def read(family_id: str, user=Depends(identity)):
        with engine.connect() as connection:
            begin_snapshot(connection)
            family_scope(connection, family_id, user["id"])
            return assemble_plan(connection, family_id, user["id"], today().isoformat())

    @router.post("/records", status_code=201)
    def create(family_id: str, body: PlanRecord, user=Depends(writer)):
        with locked_write(engine) as connection:
            family_scope(connection, family_id, user["id"], admin=True)
            check_record(connection, family_id, body)
            record_id = uuid4().hex
            connection.exec_driver_sql(
                "INSERT INTO family_plan_record "
                "(id, family_id, kind, label, amount_paise, observed_on, due_on, payer_id, joint_record_id) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (record_id, family_id, body.kind, *write_fields(body)),
            )
            store_observation(connection, record_id, body)
            audit(connection, record_id, user["id"], clock, "created", body.model_dump(mode="json"))
            return dict(plan_record(connection, family_id, record_id))

    @router.patch("/records/{record_id}")
    def edit(family_id: str, record_id: str, body: PlanEdit, user=Depends(writer)):
        with locked_write(engine) as connection:
            member = family_scope(connection, family_id, user["id"])
            previous = plan_record(connection, family_id, record_id)
            if member["role"] != "admin":
                allowed = connection.exec_driver_sql(
                    "SELECT can_edit FROM family_plan_interest WHERE record_id = ? AND account_id = ?",
                    (record_id, user["id"]),
                ).scalar()
                if not allowed:
                    raise HTTPException(403)
            if (body.revision != previous["revision"] or body.kind != previous["kind"]
                    or (body.amount_paise or 0) < previous["paid_paise"]):
                raise HTTPException(409)
            check_record(connection, family_id, body, record_id)
            connection.exec_driver_sql(
                "UPDATE family_plan_record SET label = ?, amount_paise = ?, observed_on = ?, due_on = ?, payer_id = ?, "
                "joint_record_id = ?, "
                "revision = revision + 1 WHERE id = ?", (*write_fields(body), record_id),
            )
            store_observation(connection, record_id, body)
            fields = body.model_dump(mode="json", exclude={"revision"})
            audit(connection, record_id, user["id"], clock, "updated", {
                "before": {key: previous[key] for key in fields}, "after": fields,
            })
            return dict(plan_record(connection, family_id, record_id))

    @router.put("/records/{record_id}/ownership/{account_id}", status_code=204)
    def ownership(family_id: str, record_id: str, account_id: str, body: Interest, user=Depends(writer)):
        with locked_write(engine) as connection:
            family_scope(connection, family_id, user["id"], admin=True)
            record = plan_record(connection, family_id, record_id)
            if record["kind"] not in JOINT:
                raise HTTPException(422)
            membership = connection.exec_driver_sql(
                "SELECT departed_at FROM family_membership WHERE family_id = ? AND account_id = ?",
                (family_id, account_id),
            ).first()
            if membership is None:
                raise HTTPException(404)
            if membership.departed_at is not None:
                former = connection.exec_driver_sql(
                    "SELECT share_bps FROM family_plan_interest WHERE record_id = ? AND account_id = ?",
                    (record_id, account_id),
                ).scalar()
                if former is None:
                    raise HTTPException(404)
                if body.can_edit or body.share_bps > former:
                    raise HTTPException(422)
            total = connection.exec_driver_sql(
                "SELECT coalesce(sum(share_bps),0) FROM family_plan_interest WHERE record_id = ? AND account_id <> ?",
                (record_id, account_id),
            ).scalar_one()
            if total + body.share_bps > 10000:
                raise HTTPException(409)
            connection.exec_driver_sql(
                "INSERT INTO family_plan_interest VALUES (?, ?, ?, ?) ON CONFLICT(record_id, account_id) DO UPDATE SET "
                "share_bps = excluded.share_bps, can_edit = excluded.can_edit",
                (record_id, account_id, body.share_bps, int(body.can_edit)),
            )
            audit(connection, record_id, user["id"], clock, "ownership_updated",
                  {"account_id": account_id, **body.model_dump()})
        return Response(status_code=204)

    @router.put("/records/{record_id}/link", status_code=204)
    def link(family_id: str, record_id: str, body: Link, user=Depends(writer)):
        with locked_write(engine) as connection:
            family_scope(connection, family_id, user["id"])
            record = plan_record(connection, family_id, record_id)
            item = owned_instrument(connection, user["id"], body.instrument_id)
            if record["kind"] not in JOINT or item["archived"] or item["category"] != record["kind"]:
                raise HTTPException(422)
            existing = connection.exec_driver_sql(
                "SELECT record_id FROM family_plan_link WHERE family_id = ? AND instrument_id = ?",
                (family_id, body.instrument_id),
            ).scalar()
            if existing and existing != record_id:
                raise HTTPException(409)
            if not existing:
                connection.exec_driver_sql("INSERT INTO family_plan_link VALUES (?, ?, ?)",
                                           (family_id, record_id, body.instrument_id))
                audit(connection, record_id, user["id"], clock, "linked", {})
        return Response(status_code=204)

    @router.delete("/records/{record_id}/link/{instrument_id}", status_code=204)
    def unlink(family_id: str, record_id: str, instrument_id: str, user=Depends(writer)):
        with locked_write(engine) as connection:
            family_scope(connection, family_id, user["id"])
            plan_record(connection, family_id, record_id)
            owned_instrument(connection, user["id"], instrument_id)
            deleted = connection.exec_driver_sql(
                "DELETE FROM family_plan_link WHERE family_id = ? AND record_id = ? AND instrument_id = ?",
                (family_id, record_id, instrument_id),
            )
            if deleted.rowcount:
                audit(connection, record_id, user["id"], clock, "unlinked", {})
        return Response(status_code=204)

    @router.get("/records/{record_id}/history")
    def history(family_id: str, record_id: str, user=Depends(identity)):
        with engine.connect() as connection:
            begin_snapshot(connection)
            family_scope(connection, family_id, user["id"])
            plan_record(connection, family_id, record_id)
            rows = connection.exec_driver_sql(
                "SELECT h.id, a.username AS actor, h.changed_at, h.action, h.details FROM family_plan_history h "
                "JOIN account a ON a.id = h.actor_id WHERE h.record_id = ? "
                "AND (h.purge_after IS NULL OR h.purge_after > ?) ORDER BY h.id DESC", (record_id, int(clock())),
            ).mappings()
            return [{**row, "details": json.loads(row["details"])} for row in rows]

    @router.put("/records/{record_id}/contributions/{key}", status_code=204)
    def pledge(family_id: str, record_id: str, key: UUID, body: Pledge, user=Depends(writer)):
        with locked_write(engine) as connection:
            family_scope(connection, family_id, user["id"])
            record = plan_record(connection, family_id, record_id)
            if record["kind"] in JOINT:
                raise HTTPException(422)
            values = (record_id, user["id"], str(key))
            existing = connection.exec_driver_sql(
                "SELECT amount_paise, pledged_on FROM family_plan_contribution WHERE record_id = ? AND account_id = ? AND id = ?",
                values,
            ).first()
            if existing:
                if (existing.amount_paise, existing.pledged_on) != (body.amount_paise, body.pledged_on.isoformat()):
                    raise HTTPException(409)
            else:
                if body.pledged_on < today():
                    raise HTTPException(422)
                connection.exec_driver_sql(
                    "INSERT INTO family_plan_contribution "
                    "(record_id, account_id, id, pledged_on, amount_paise, status) VALUES (?, ?, ?, ?, ?, 'pledged')",
                    (*values, body.pledged_on.isoformat(), body.amount_paise),
                )
                audit(connection, record_id, user["id"], clock, "pledged", {"amount_paise": body.amount_paise})
        return Response(status_code=204)

    @router.post("/records/{record_id}/contributions/{account_id}/{key}/{action}", status_code=204)
    def transition(family_id: str, record_id: str, account_id: str, key: UUID,
                   action: Literal["receive", "withdraw"], user=Depends(writer)):
        with locked_write(engine) as connection:
            member = family_scope(connection, family_id, user["id"])
            record = plan_record(connection, family_id, record_id)
            if action == "receive" and member["role"] != "admin" and record["payer_id"] != user["id"]:
                raise HTTPException(403)
            if action == "withdraw" and account_id != user["id"]:
                raise HTTPException(403)
            args = (record_id, account_id, str(key))
            previous = connection.exec_driver_sql(
                "SELECT status FROM family_plan_contribution WHERE record_id = ? AND account_id = ? AND id = ?", args,
            ).scalar()
            status = "received" if action == "receive" else "withdrawn"
            if previous is None:
                raise HTTPException(404)
            if previous != status:
                if previous != "pledged":
                    raise HTTPException(409)
                connection.exec_driver_sql(
                    "UPDATE family_plan_contribution SET status = ?, received_on = ? "
                    "WHERE record_id = ? AND account_id = ? AND id = ?",
                    (status, today().isoformat() if action == "receive" else None, *args),
                )
                audit(connection, record_id, user["id"], clock, status, {"account_id": account_id})
        return Response(status_code=204)

    @router.post("/records/{record_id}/payments", status_code=204)
    def pay(family_id: str, record_id: str, body: Payment, user=Depends(writer)):
        with locked_write(engine) as connection:
            member = family_scope(connection, family_id, user["id"])
            record = plan_record(connection, family_id, record_id)
            if member["role"] != "admin" and record["payer_id"] != user["id"]:
                raise HTTPException(403)
            total = record["paid_paise"] + body.amount_paise
            if record["kind"] != "bill" or body.revision != record["revision"] or total > record["amount_paise"]:
                raise HTTPException(409)
            connection.exec_driver_sql(
                "UPDATE family_plan_record SET paid_paise = ?, revision = revision + 1 WHERE id = ?", (total, record_id),
            )
            connection.exec_driver_sql(
                "INSERT INTO family_payment_day VALUES (?, ?, ?) ON CONFLICT(record_id, day) "
                "DO UPDATE SET amount_paise = family_payment_day.amount_paise + excluded.amount_paise",
                (record_id, today().isoformat(), body.amount_paise),
            )
            audit(connection, record_id, user["id"], clock, "payment_recorded", {"amount_paise": body.amount_paise})
        return Response(status_code=204)

    return router
