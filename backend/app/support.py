"""Local support permissions are independent of all family and finance roles."""
import hashlib
import json
import os
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .families import locked_write, mutation_identity
from .inventory import Label, cash_creation_id
from .storage import begin_snapshot


class Create(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    category: Literal["Account access","Family sharing","Financial calculations","Documents","Other"]
    subject: Label
    description: str = Field(min_length=1,max_length=2000)
    request_id: str | None = None
    consent: bool = Field(default=False,strict=True)


class Action(BaseModel, extra="forbid"):
    revision: int
    action: Literal["claim","reply","note","ask","resolve","close","request reopen","reopen","escalate","release","read"]
    message: str = Field(default="",max_length=2000)


class Ticket(BaseModel):
    id: str
    category: str
    status: str
    priority: str
    updated: int
    revision: int
    role: str
    subject: str | None = None
    diagnostic: dict | None = None
    unread: bool = False
    history: list[dict] = []


class Inbox(BaseModel):
    operator: bool
    tickets: list[Ticket]


def operators():
    return set(os.getenv("FINLIFE_SUPPORT_IDS","").split(",")) - {""}


def role(row,actor):
    if row["owner"] == actor:
        return "requester"
    allowed = operators()
    if actor in allowed:
        if row["assigned"] == actor:
            return "assigned"
        if row["assigned"] not in allowed:
            return "queue"
    return None


def get(db,key,actor):
    row = db.exec_driver_sql("SELECT * FROM support_ticket WHERE id=?", (key,)).mappings().first()
    if not row or not role(row,actor):
        raise HTTPException(404)
    return row


def present(db,row,actor):
    access = role(row,actor)
    if not access:
        raise HTTPException(404)
    result = Ticket(**{k:row[k] for k in ("id","category","status","priority","updated","revision")},role=access)
    if access=="queue":
        return result
    result.subject = row["subject"]
    result.unread = access=="requester" and bool(row["unread"])
    result.diagnostic = json.loads(row["diagnostic"]) if row["diagnostic"] else None
    query = "SELECT details FROM ticket_event WHERE ticket=?"
    if access=="requester":
        query += " AND NOT internal"
    result.history = [json.loads(r[0]) for r in db.exec_driver_sql(query+" ORDER BY id",(row["id"],))]
    return result


def record(db,key,actor,action,message,status,now,internal=False):
    owner = db.exec_driver_sql("SELECT owner FROM support_ticket WHERE id=?", (key,)).scalar_one()
    data = dict(sender="Requester" if actor==owner else "Support",action=action,message=message,status=status,time=now)
    db.exec_driver_sql("INSERT INTO ticket_event (ticket,actor,internal,details) VALUES (?,?,?,?)",
                       (key,actor,internal,json.dumps(data)))


def support_router(engine,identity,clock,origin,events):
    router = APIRouter(prefix="/api/v1/support",tags=["Support"])
    writer = mutation_identity(identity,origin)

    @router.get("/notifications",response_model=list[str])
    def notifications(user=Depends(identity)):
        with engine.connect() as db:
            return db.exec_driver_sql("SELECT id FROM support_ticket WHERE owner=? AND unread ORDER BY updated DESC",
                                      (user["id"],)).scalars().all()

    @router.get("/tickets",response_model=Inbox)
    def tickets(user=Depends(identity)):
        actor = user["id"]
        operator = actor in operators()
        with engine.connect() as db:
            begin_snapshot(db)
            rows = db.exec_driver_sql("SELECT * FROM support_ticket WHERE owner=? OR ? ORDER BY updated DESC,id",
                                       (actor,operator)).mappings().all()
            return Inbox(operator=operator,tickets=[present(db,r,actor) for r in rows if role(r,actor)])

    @router.get("/tickets/{ticket_id}",response_model=Ticket)
    def detail(ticket_id: str,user=Depends(identity)):
        with engine.connect() as db:
            begin_snapshot(db)
            row = get(db,ticket_id,user["id"])
            if role(row,user["id"])=="queue":
                raise HTTPException(404)
            return present(db,row,user["id"])

    @router.post("/tickets",response_model=Ticket,status_code=201)
    def create(body: Create,user=Depends(writer),
               key: str=Header(alias="Idempotency-Key",min_length=1,max_length=80)):
        actor,now = user["id"],int(clock())
        ref = cash_creation_id("ticket",actor,"",key)
        digest = hashlib.sha256(body.model_dump_json().encode()).hexdigest()
        with locked_write(engine) as db:
            if db.exec_driver_sql("SELECT 1 FROM support_ticket WHERE id=?",(ref,)).first():
                row = get(db,ref,actor)
                if row["digest"]!=digest:
                    raise HTTPException(409)
                return present(db,row,actor)
            diagnostic = None
            if body.request_id is not None or body.consent:
                match = next((e for owner,e in tuple(events) if owner==actor and e["request_id"]==body.request_id),None)
                if not body.consent or not match:
                    raise HTTPException(422)
                diagnostic = json.dumps({k:match[k] for k in ("request_id","operation","status")})
            db.exec_driver_sql(
                "INSERT INTO support_ticket (id,owner,category,subject,diagnostic,digest,status,priority,revision,unread,updated) "
                "VALUES (?,?,?,?,?,?,'Open','Normal',1,false,?)",
                (ref,actor,body.category,body.subject,diagnostic,digest,now))
            record(db,ref,actor,"submitted",body.description,"Open",now)
            return present(db,get(db,ref,actor),actor)

    @router.post("/tickets/{ticket_id}/actions",response_model=Ticket)
    def change(ticket_id: str,body: Action,user=Depends(writer)):
        actor,now = user["id"],int(clock())
        with locked_write(engine) as db:
            row = get(db,ticket_id,actor)
            access = role(row,actor)
            action = body.action
            if access=="queue" and action!="claim":
                raise HTTPException(404)
            if body.revision!=row["revision"]:
                raise HTTPException(409)
            status,assigned,priority = row["status"],row["assigned"],row["priority"]
            message = body.message.strip()
            if action in ("reply","note","ask","resolve","request reopen","escalate") and not message:
                raise HTTPException(422)
            if access=="requester":
                if action=="read":
                    db.exec_driver_sql("UPDATE support_ticket SET unread=false WHERE id=?",(ticket_id,))
                    return present(db,get(db,ticket_id,actor),actor)
                if action=="request reopen" and status=="Resolved":
                    if present(db,row,actor).history[-1]["action"]=="request reopen":
                        raise HTTPException(409)
                elif action=="close" and status=="Resolved":
                    status = "Closed"
                elif action=="reply" and status not in ("Resolved","Closed"):
                    if status=="Waiting for user":
                        status="In progress"
                else:
                    raise HTTPException(403)
            elif access=="queue":
                if status=="Closed":
                    raise HTTPException(409)
                assigned=actor
                if status=="Open":
                    status="In progress"
            elif status=="Closed":
                raise HTTPException(409)
            elif action=="release":
                assigned=None
            elif action=="escalate":
                priority="Urgent"
            elif action=="note":
                record(db,ticket_id,actor,action,message,status,now,True)
                return present(db,row,actor)
            elif action=="reopen" and status=="Resolved":
                status="In progress"
            elif status!="Resolved" and action in ("reply","ask","resolve"):
                status={"ask":"Waiting for user","resolve":"Resolved","reply":"In progress"}[action]
            else:
                raise HTTPException(409)
            db.exec_driver_sql(
                "UPDATE support_ticket SET assigned=?,status=?,priority=?,revision=revision+1,unread=?,updated=? WHERE id=?",
                (assigned,status,priority,access!="requester",now,ticket_id))
            record(db,ticket_id,actor,action,message,status,now)
            return present(db,get(db,ticket_id,actor),actor)
    return router
