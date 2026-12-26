"""Offline demonstration adapters. Consent is consumed by one synchronous summary."""
from datetime import UTC, datetime
import json
from typing import Literal
from uuid import uuid4

from . import disclosure
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict

from .families import family_scope, locked_write, mutation_identity
from .family_planning import assemble_plan
from .forecast import make_forecast
from .inventory import INSTRUMENTS

Model = Literal["brief", "detailed", "hosted-demo"]


class Add(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model: Model


class Profile(BaseModel):
    id: str
    model: Model
    status: str
    decision: str | None


class Action(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["test", "activate", "disable"]


class Consent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["allow_once", "decline", "revoke"]
    scope: Literal["forecast", "family", "record", "document"] | None = None
    resource_id: str | None = None


class Summary(BaseModel):
    model: Model
    summary: str
    facts: dict[str, int | None]


QUERY = """SELECT p.id, p.model, p.status, c.decision FROM model_profile p
           LEFT JOIN model_consent c ON c.profile_id=p.id WHERE p.owner_id=?"""


def owned(db, actor, key):
    row = db.exec_driver_sql(QUERY + " AND p.id=?", (actor, key)).mappings().first()
    if not row:
        raise HTTPException(404)
    return Profile(**row)


def snapshot(db, actor, body, day):
    key = body.resource_id
    if body.scope == "forecast" and key is None:
        report = make_forecast(db, actor, day, 90)
        opening = report["starting_cash_paise"]
        closing = report["series"][-1]["available_cash_paise"] if report["series"] else opening
        return dict(opening_paise=opening, closing_paise=closing, warnings=len(report["missing_inputs"]))
    if not key:
        raise HTTPException(422)
    if body.scope == "family":
        family_scope(db, key, actor)
        records = assemble_plan(db, key, actor, day.isoformat())["records"]
        bills = [r for r in records if r["kind"] == "bill"]
        return dict(pledged_paise=sum(r["eligible_pledged_paise"] for r in bills),
                    projected_gap_paise=sum(r["projected_gap_paise"] for r in bills))
    if body.scope == "record":
        row = db.exec_driver_sql(INSTRUMENTS + " WHERE i.owner_id=? AND i.id=? AND NOT i.archived",
                                 (day.isoformat(), actor, key)).mappings().first()
        if row is None:
            raise HTTPException(404)
        return dict(value_paise=row["amount_paise"])
    if body.scope == "document":
        fields = db.exec_driver_sql(
            "SELECT d.fields FROM instrument_document d JOIN instrument i ON d.instrument_id=i.id "
            "WHERE i.owner_id=? AND d.id=?", (actor, key)).scalar()
        if fields is None:
            raise HTTPException(404)
        return dict(extracted_fields=len(json.loads(fields)))
    raise HTTPException(422)


def explain(model, facts):
    if model == "hosted-demo":
        raise HTTPException(403)
    if "closing_paise" in facts:
        a, b = facts["opening_paise"], facts["closing_paise"]
        if a is None or b is None:
            return "Add a dated account balance to compare cash."
        trend = "rises" if b > a else "falls" if b < a else "stays level"
        short = f"Projected cash {trend} over 90 days."
        detail = " This includes expected receipts. Check missing inputs in Forecast."
    elif "pledged_paise" in facts:
        short = "Shared bills have a funding gap." if facts["projected_gap_paise"] else "No projected shared bill gap."
        detail = " Eligible pledges count toward projected funding but are not receipts."
    elif "value_paise" in facts:
        short = "No dated value available." if facts["value_paise"] is None else "Latest recorded value available."
        detail = " The value comes from My money, without a live price lookup."
    else:
        short = "Fields available for review." if facts["extracted_fields"] else "No fields identified."
        detail = " Check the original file in Documents before confirming a balance."
    return short + (detail if model == "detailed" else "")


def profiles_router(engine, identity, clock, origin):
    router = APIRouter(prefix="/api/v1/model-profiles", tags=["Model settings"])
    writer = mutation_identity(identity, origin)

    @router.get("", response_model=list[Profile])
    def profiles(user=Depends(identity)):
        with engine.connect() as db:
            return db.exec_driver_sql(QUERY+" ORDER BY p.model", (user["id"],)).mappings().all()

    @router.post("", response_model=Profile, status_code=201)
    def add_profile(body: Add, user=Depends(writer)):
        with locked_write(engine) as db:
            db.exec_driver_sql("INSERT INTO model_profile (id,owner_id,model,status) VALUES (?,?,?,'new') "
                               "ON CONFLICT(owner_id,model) DO NOTHING", (uuid4().hex, user["id"], body.model))
            return db.exec_driver_sql(QUERY+" AND p.model=?", (user["id"], body.model)).mappings().one()

    @router.post("/{profile_id}/actions", response_model=Profile)
    def change_profile(profile_id: str, body: Action, user=Depends(writer)):
        actor = user["id"]
        with locked_write(engine) as db:
            profile = owned(db, actor, profile_id)
            if body.action in ("test", "activate"):
                disclosure.require_local(db, actor)
            if body.action == "test":
                try:
                    explain(profile.model, dict(opening_paise=100, closing_paise=200))
                except HTTPException as exc:
                    if profile.model != "hosted-demo" or exc.status_code != 403:
                        raise
                else:
                    if profile.model == "hosted-demo":
                        raise HTTPException(409)
                status = "active" if profile.status == "active" else "tested"
            elif body.action == "activate":
                if profile.status not in ("tested", "active"):
                    raise HTTPException(409)
                db.exec_driver_sql("DELETE FROM model_consent WHERE profile_id IN "
                                   "(SELECT id FROM model_profile WHERE owner_id=?)", (actor,))
                db.exec_driver_sql("UPDATE model_profile SET status='tested' WHERE owner_id=? AND status='active'",
                                   (actor,))
                status = "active"
            else:
                db.exec_driver_sql("DELETE FROM model_consent WHERE profile_id=?", (profile_id,))
                status = "disabled"
            db.exec_driver_sql("UPDATE model_profile SET status=?,access_version=access_version+1 WHERE id=?", (status, profile_id))
            return owned(db, actor, profile_id)

    @router.delete("/{profile_id}", status_code=204)
    def remove_profile(profile_id: str, user=Depends(writer)):
        with locked_write(engine) as db:
            owned(db, user["id"], profile_id)
            db.exec_driver_sql("DELETE FROM model_profile WHERE id=?", (profile_id,))
        return Response(status_code=204)

    @router.post("/{profile_id}/consents", response_model=Summary)
    def summarize_once(profile_id: str, body: Consent, user=Depends(writer)):
        actor = user["id"]
        with locked_write(engine) as db:
            profile = owned(db, actor, profile_id)
            if profile.status != "active":
                raise HTTPException(409)
            facts = {}
            message = "Access revoked." if body.decision == "revoke" else "Sharing declined."
            if body.decision == "allow_once":
                disclosure.require_local(db, actor)
                if profile.model == "hosted-demo":
                    raise HTTPException(403)
                facts = snapshot(db, actor, body, datetime.fromtimestamp(clock(), UTC).date())
                message = explain(profile.model, facts)
            elif body.resource_id is not None:
                raise HTTPException(422)
            db.exec_driver_sql("DELETE FROM model_consent WHERE profile_id=?", (profile_id,))
            db.exec_driver_sql("UPDATE model_profile SET access_version=access_version+1 WHERE id=?", (profile_id,))
            db.exec_driver_sql("INSERT INTO model_consent (profile_id,decision,scope,resource_id,decided_at) "
                               "VALUES (?,?,?,?,?)", (profile_id, body.decision, body.scope, body.resource_id, int(clock())))
            return Summary(model=profile.model, summary=message, facts=facts)

    return router
