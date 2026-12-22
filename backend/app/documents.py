"""Owner-only statements. A separate confirmation records a dated valuation."""
from datetime import UTC, date, datetime
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel

from .families import locked_write, mutation_identity
from .portfolio import Review, reconcile
from .inventory import Money, owned_instrument


class FieldEvidence(BaseModel):
    label: str
    value: str
    source: str
    page: int


class Document(BaseModel):
    id: str
    instrument_id: str
    name: str
    kind: str
    uploaded_at: datetime
    state: Literal["review", "confirmed", "rejected"]
    history: list[str]
    fields: list[FieldEvidence]
    target_revision: str
    current_paise: int | None
    current_date: date | None


class Link(BaseModel):
    instrument_id: str
    target_revision: str


class Decision(BaseModel):
    action: Literal["confirm", "reject"]
    target_revision: str
    amount_paise: Money | None = None
    observed_on: date | None = None


QUERY = """
SELECT d.id,d.instrument_id,d.name,d.kind,d.uploaded_at,d.state,d.fields,d.decision,d.history,d.digest,i.label,
       i.revision,i.archived,v.id AS valuation_id,v.amount_paise AS current_paise,
       v.observed_on AS current_date
FROM instrument_document d JOIN instrument i ON i.id=d.instrument_id
LEFT JOIN valuation v ON v.id=(SELECT id FROM valuation WHERE instrument_id=i.id AND observed_on<=?
                               ORDER BY observed_on DESC,id DESC LIMIT 1)
WHERE i.owner_id=?
"""


def present(row):
    history = json.loads(row["history"])
    return Document(**{**row, "history": history, "fields": json.loads(row["fields"]),
                       "target_revision": f"{len(history)}-{row['state']}-{row['revision']}-{row['valuation_id']}"})


def documents_router(engine, identity, clock, origin):
    router = APIRouter(prefix="/api/v1/documents", tags=["Private documents"])
    writer = mutation_identity(identity, origin)

    def today():
        return datetime.fromtimestamp(clock(), UTC).date().isoformat()

    def find(connection, actor, document_id):
        row = connection.exec_driver_sql(QUERY + " AND d.id=?", (today(), actor, document_id)).mappings().first()
        if row is None:
            raise HTTPException(404)
        return row


    def parse(file, portfolio=False):
        data = file.file.read(2_000_001)
        name = Path(file.filename or "").name
        extension = ".pdf" if data.startswith(b"%PDF-") else ".txt"
        if len(data) > 2_000_000 or len(name) > 150 or not name.lower().endswith((".txt", ".csv") if portfolio and extension == ".txt" else extension):
            raise HTTPException(422)
        try:
            fields = subprocess.run([sys.executable, str(Path(__file__).with_name("statement.py")), *(["--portfolio"] if portfolio else [])],
                                    input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                    timeout=6, check=True).stdout.decode()
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            raise HTTPException(422) from None
        return data, name, fields

    @router.post("/portfolio", response_model=Review)
    def portfolio(file: UploadFile, observed_on: date = Form(), approval: str = Form(""),
                  user=Depends(writer)):
        """Preview consolidated positions. Resubmit with the preview revision to apply."""
        if observed_on.isoformat() > today():
            raise HTTPException(422)
        _, _, fields = parse(file, True)
        with locked_write(engine) as connection:
            return reconcile(connection, user["id"], observed_on.isoformat(), json.loads(fields), approval)

    @router.get("", response_model=list[Document])
    def list_documents(user=Depends(identity)):
        with engine.connect() as connection:
            rows = connection.exec_driver_sql(QUERY + " ORDER BY d.uploaded_at DESC", (today(), user["id"]))
            return [present(row) for row in rows.mappings()]

    @router.post("", response_model=Document, status_code=201)
    def upload_document(file: UploadFile, instrument_id: str = Form(min_length=1),
                        kind: Literal["Statement", "Policy", "Receipt", "Other"] = Form(),
                        user=Depends(writer)):
        with engine.connect() as connection:
            owned_instrument(connection, user["id"], instrument_id)
        data, name, fields = parse(file)
        digest = hashlib.sha256(data).hexdigest()
        with locked_write(engine) as connection:
            if owned_instrument(connection, user["id"], instrument_id)["archived"]:
                raise HTTPException(409)
            connection.exec_driver_sql(
                "INSERT INTO instrument_document (id,instrument_id,name,kind,digest,uploaded_at,content,fields,state) "
                "VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(instrument_id,digest) DO NOTHING",
                (uuid4().hex, instrument_id, name, kind, digest, datetime.fromtimestamp(clock(), UTC).isoformat(),
                 data, fields, "review"))
            return present(connection.exec_driver_sql(QUERY + " AND d.instrument_id=? AND d.digest=?",
                                                       (today(), user["id"], instrument_id, digest)).mappings().one())

    @router.get("/{document_id}/content", response_class=Response,
                responses={200: {"content": {"application/octet-stream": {"schema": {"type": "string", "format": "binary"}}}}})
    def download_document(document_id: str, user=Depends(identity)):
        with engine.connect() as connection:
            data = connection.exec_driver_sql(
                "SELECT d.content FROM instrument_document d JOIN instrument i ON i.id=d.instrument_id "
                "WHERE d.id=? AND i.owner_id=?", (document_id, user["id"])).scalar()
            if data is None:
                raise HTTPException(404)
            return Response(bytes(data), media_type="application/octet-stream",
                            headers={"Content-Disposition": "attachment", "X-Content-Type-Options": "nosniff"})

    @router.post("/{document_id}/decision", response_model=Document)
    def review_balance(document_id: str, body: Decision, user=Depends(writer)):
        with locked_write(engine) as connection:
            row = find(connection, user["id"], document_id)
            if row["decision"] == body.model_dump_json():
                return present(row)
            if row["state"] != "review" or present(row).target_revision != body.target_revision:
                raise HTTPException(409)
            if body.action == "confirm":
                if row["archived"] or body.amount_paise is None or not body.observed_on:
                    raise HTTPException(422)
                if body.observed_on > datetime.fromtimestamp(clock(), UTC).date():
                    raise HTTPException(422)
                connection.exec_driver_sql("INSERT INTO valuation (instrument_id,observed_on,amount_paise) VALUES (?,?,?)",
                                           (row["instrument_id"], body.observed_on.isoformat(), body.amount_paise))
            connection.exec_driver_sql("UPDATE instrument_document SET state=?,decision=? WHERE id=?",
                                       ("confirmed" if body.action == "confirm" else "rejected",
                                        body.model_dump_json(), document_id))
            return present(find(connection, user["id"], document_id))

    @router.put("/{document_id}/link", response_model=Document)
    def change_link(document_id: str, body: Link, user=Depends(writer)):
        with locked_write(engine) as connection:
            row = find(connection, user["id"], document_id)
            target = owned_instrument(connection, user["id"], body.instrument_id)
            if target["archived"] or present(row).target_revision != body.target_revision:
                raise HTTPException(409)
            if connection.exec_driver_sql(
                "SELECT id FROM instrument_document WHERE instrument_id=? AND digest=?",
                (body.instrument_id, row["digest"]),
            ).first():
                raise HTTPException(409)
            history = json.loads(row["history"])
            history.append(f"{datetime.fromtimestamp(clock(), UTC).isoformat()} · {row['label']} · {row['state']}")
            connection.exec_driver_sql(
                "UPDATE instrument_document SET instrument_id=?, history=?, state='review', decision=NULL WHERE id=?",
                (body.instrument_id, json.dumps(history), document_id))
            return present(find(connection, user["id"], document_id))

    @router.delete("/{document_id}", status_code=204)
    def delete_document(document_id: str, user=Depends(writer)):
        with locked_write(engine) as connection:
            find(connection, user["id"], document_id)
            connection.exec_driver_sql("DELETE FROM instrument_document WHERE id=?", (document_id,))
        return Response(status_code=204)

    return router
