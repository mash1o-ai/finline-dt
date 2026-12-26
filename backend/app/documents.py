"""Owner-only statements. A separate confirmation records a dated valuation."""
from datetime import UTC, date, datetime
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from typing import Literal
from uuid import uuid4

from . import disclosure
from fastapi import APIRouter, Depends, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel

from .hosted_profiles import resolve
from . import document_ai, payroll, retrieval, document_plans, card_offers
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
    index_revision: str | None
    unreadable_pages: list[int]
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
SELECT (SELECT COUNT(*) FROM document_plan p WHERE p.instrument_id=i.id) AS plan_count,d.index_revision,d.unreadable_pages,d.id,d.instrument_id,d.name,d.kind,d.uploaded_at,d.state,d.fields,d.decision,d.history,d.digest,i.label,
       i.revision,i.archived,v.id AS valuation_id,v.amount_paise AS current_paise,
       v.observed_on AS current_date
FROM instrument_document d JOIN instrument i ON i.id=d.instrument_id
LEFT JOIN valuation v ON v.id=(SELECT id FROM valuation WHERE instrument_id=i.id AND observed_on<=?
                               ORDER BY observed_on DESC,id DESC LIMIT 1)
WHERE i.owner_id=?
"""


def present(row):
    history = json.loads(row["history"])
    return Document(**{**row, "unreadable_pages": json.loads(row["unreadable_pages"]), "history": history, "fields": json.loads(row["fields"]),
                       "target_revision": f"{len(history)}-{row['state']}-{row['revision']}-{row['valuation_id']}-{row['plan_count']}"})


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
        return data, name, extract(data, portfolio)

    def extract(data, portfolio=False):
        try:
            fields = subprocess.run([sys.executable, str(Path(__file__).with_name("statement.py")), *(["--portfolio"] if portfolio else [])],
                                    input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                    timeout=6, check=True).stdout.decode()
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            raise HTTPException(422) from None
        return fields

    @router.post("/scan-preview", response_model=list[dict])
    def scan(file: UploadFile, password: str = Form("", max_length=256), user=Depends(writer)):
        data = file.file.read(2_000_001)
        if len(data)>2_000_000 or not data.startswith(b"%PDF-"):
            raise HTTPException(422)
        try:
            result = subprocess.run([sys.executable, str(Path(__file__).with_name("scan.py"))],
                input=json.dumps(password).encode()+b"\n"+data, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,timeout=55,check=True)
            return json.loads(result.stdout)
        except (subprocess.SubprocessError, ValueError):
            raise HTTPException(422) from None

    @router.post("/classify", response_model=dict)
    def classify(file: UploadFile, user=Depends(writer)):
        """Preview one file in a local batch. The browser retains pending files."""
        data, name, raw = parse(file)
        extraction = json.loads(raw)
        rules = [
            ("Form 16","Other",r"form\s*16\b","income"),
            ("eCAS","Statement",r"portfolio composition|consolidated account statement|\becas\b","investment"),
            ("Payslip","Other",r"net pay|pay\s*slip|gross earnings","income"),
            ("Card bill","Card statement",r"credit card|minimum amount due","liability"),
            ("Property","Other",r"sale deed|property tax|title deed","asset"),
            ("Policy","Policy",r"premium|policy number|sum insured","insurance"),
            ("Loan","Statement",r"\bemi\b|loan statement|outstanding principal","liability"),
            ("Bank","Statement",r"bank statement|opening balance|account statement","account"),
            ("Receipt","Receipt",r"invoice|receipt|total paid","bill")]
        lines = [(page,line) for page,group in enumerate(extraction["pages"],1) for line in group]
        hits = [(label,kind,category,page,line[:240]) for label,kind,pattern,category in rules
                for page,line in next(([(n,t)] for n,t in lines if re.search(pattern,t,re.I)),[])]
        label,kind,category,page,line = hits[0] if hits else ("Unclassified","Other","",None,"")
        with engine.connect() as db:
            items = db.exec_driver_sql("SELECT id,label,category FROM instrument WHERE owner_id=? AND NOT archived",
                                       (user["id"],)).all()
        matches = [key for key,title,cat in items if cat==category and
                   any(title.casefold() in text.casefold() for _,text in lines)]
        return dict(label=label,kind=kind,page=page,evidence=line,matches=matches,
                    confidence="High" if len(hits)==1 else "Review",
                    fields=extraction["fields"],unreadable=extraction["incomplete"])

    @router.get("/payroll", response_model=list[payroll.Entry])
    def payroll_history(user=Depends(identity)):
        with engine.connect() as db:
            return db.exec_driver_sql(
                "SELECT p.label,p.amount_paise,p.instrument_id,e.instrument_id AS salary_id,e.due_on AS paid_on "
                "FROM payroll_component p JOIN cash_event e ON p.event_id=e.id "
                "JOIN instrument i ON i.id=e.instrument_id WHERE i.owner_id=? ORDER BY e.due_on DESC,p.label",
                (user["id"],)).mappings().all()

    @router.post("/payroll", response_model=payroll.Preview)
    def import_payroll(file: UploadFile | None = None, document_id: str | None = Form(None),
                       approval: str | None = Form(None), user=Depends(writer)):
        """Preview a payslip. Supply the reviewed Approval JSON to post one net receipt."""
        actor = user["id"]
        if bool(file) == bool(document_id):
            raise HTTPException(422)
        if file:
            data, name, raw = parse(file)
        else:
            with engine.connect() as db:
                original = find(db, actor, document_id)
                data = bytes(db.exec_driver_sql("SELECT content FROM instrument_document WHERE id=?",
                                                (document_id,)).scalar_one())
            raw = extract(data)
        extraction = json.loads(raw)
        result = payroll.analyze(data, extraction)
        if approval is None:
            return result
        try:
            body = payroll.Approval.model_validate_json(approval)
        except ValueError:
            raise HTTPException(422) from None
        with locked_write(engine) as db:
            if document_id and find(db, actor, document_id)["history"] != original["history"]:
                raise HTTPException(409)
            salary = payroll.apply(db, actor, result, body, today())
            if salary and file:
                existing = db.exec_driver_sql(
                    "SELECT id FROM instrument_document WHERE digest=? AND instrument_id=?",
                    (result.digest, salary)).first()
                if not existing:
                    key = uuid4().hex
                    db.exec_driver_sql(
                        "INSERT INTO instrument_document (id,instrument_id,name,kind,digest,uploaded_at,content,fields,state) "
                        "VALUES (?,?,?,'Payslip',?,?,?,?,'confirmed')",
                        (key,salary,name,result.digest,datetime.fromtimestamp(clock(), UTC).isoformat(),
                         data,json.dumps(extraction["fields"])))
                    retrieval.index(db,key,extraction)
            result.applied = True
            return result

    @router.post("/portfolio", response_model=Review)
    def portfolio(file: UploadFile | None = None, observed_on: date | None = Form(None),
                  document_id: str | None = Form(None), approval: str = Form(""), user=Depends(writer)):
        """Preview or confirm holdings from an upload or one owned document."""
        if bool(file) == bool(document_id):
            raise HTTPException(422)
        if document_id:
            with engine.connect() as db:
                name = find(db, user["id"], document_id)["name"]
                data = bytes(db.exec_driver_sql("SELECT content FROM instrument_document WHERE id=?",
                                                (document_id,)).scalar_one())
            fields = extract(data, True)
        else:
            data, name, fields = parse(file, True)
        parsed = json.loads(fields)
        day = parsed.get("observed_on") or (observed_on and observed_on.isoformat())
        if not day or day > today() or (observed_on and observed_on.isoformat() != day):
            raise HTTPException(422)
        extraction = json.loads(extract(data)) if approval and file else None
        with locked_write(engine) as connection:
            if document_id:
                find(connection, user["id"], document_id)
            result = reconcile(connection, user["id"], day, parsed["rows"], approval)
            anchor = next((r for r in result.rows if r.action != "Older"), None)
            if approval and anchor and document_id:
                connection.exec_driver_sql(
                    "UPDATE instrument_document SET state='confirmed' WHERE id=? AND kind='eCAS'", (document_id,))
            if approval and anchor and file:
                iid = connection.exec_driver_sql(
                    "SELECT i.id FROM instrument i JOIN holding_snapshot h ON h.instrument_id=i.id "
                    "WHERE i.owner_id=? AND h.isin=? LIMIT 1", (user["id"], anchor.isin)).scalar_one()
                key = uuid4().hex
                inserted = connection.exec_driver_sql(
                    "INSERT INTO instrument_document (id,instrument_id,name,kind,digest,uploaded_at,content,fields,state) "
                    "VALUES (?,?,?,'eCAS',?,?,?,?,'confirmed') ON CONFLICT(instrument_id,digest) DO NOTHING RETURNING id",
                    (key,iid,name,hashlib.sha256(data).hexdigest(),datetime.fromtimestamp(clock(), UTC).isoformat(),
                     data,json.dumps(extraction["fields"]))).scalar()
                if inserted:
                    retrieval.index(connection,key,extraction)
            return result

    @router.get("/plans", response_model=list[document_plans.Plan])
    def plans(user=Depends(identity)):
        with engine.connect() as db:
            return document_plans.history(db, user["id"])

    @router.post("/offers/search", response_model=list[card_offers.Link])
    def find_offers(body: card_offers.Search, user=Depends(writer)):
        if not body.allow_once:
            raise HTTPException(403)
        with engine.connect() as db:
            item = owned_instrument(db, user["id"], body.instrument_id)
            if item["archived"] or item["kind"] != "Credit card" or item["category"] != "liability":
                raise HTTPException(409)
            matches = [p.terms for p in document_plans.history(db, user["id"])
                       if p.kind == "Card statement" and p.instrument_id == body.instrument_id]
            if not any(" ".join(filter(None, (t.bank,t.product,t.network))) == body.public_name for t in matches):
                raise HTTPException(422)
        return card_offers.search(body.public_name)

    @router.get("/offers", response_model=list[card_offers.Offer])
    def list_offers(user=Depends(identity)):
        with engine.connect() as db:
            return [offer for offer, _ in card_offers.active_cards(db, user["id"])]

    @router.post("/offers", response_model=card_offers.Offer)
    def save_offer(body: card_offers.Offer, user=Depends(writer)):
        with locked_write(engine) as db:
            return card_offers.save(db, user["id"], body)

    @router.post("/compare", response_model=list[card_offers.Result])
    def compare_offers(body: card_offers.Purchase, user=Depends(writer)):
        with engine.connect() as db:
            return card_offers.compare(db, user["id"], body)

    @router.post("/{document_id}/plan", response_model=document_plans.Plan)
    def review_plan(document_id: str, body: document_plans.Terms, confirm: bool = False, user=Depends(writer)):
        """Preview reviewed terms. Confirm to record the plan and its cash flows together."""
        with locked_write(engine) as db:
            row = find(db, user["id"], document_id)
            if row["decision"] and row["state"] == "confirmed":
                saved = json.loads(row["decision"])
                if "terms" in saved and document_plans.Terms(**saved["terms"]) == body:
                    return saved
            if row["state"] != "review" or present(row).target_revision != body.target_revision:
                raise HTTPException(409)
            return document_plans.apply(db, user, row, body, date.fromisoformat(today()), clock, confirm)

    @router.get("", response_model=list[Document])
    def list_documents(user=Depends(identity)):
        with engine.connect() as connection:
            rows = connection.exec_driver_sql(QUERY + " ORDER BY d.uploaded_at DESC", (today(), user["id"]))
            return [present(row) for row in rows.mappings()]

    @router.post("", response_model=Document, status_code=201)
    def upload_document(file: UploadFile, instrument_id: str = Form(min_length=1),
                        kind: Literal["Statement", "Policy", "Receipt", "Warranty", "Card statement", "Other"] = Form(),
                        user=Depends(writer)):
        with engine.connect() as connection:
            owned_instrument(connection, user["id"], instrument_id)
        data, name, fields = parse(file)
        extraction = json.loads(fields)
        if kind in ("Statement", "Other") and any(
                "PORTFOLIO COMPOSITION" in line for page in extraction["pages"] for line in page):
            kind = "eCAS"
        digest = hashlib.sha256(data).hexdigest()
        with locked_write(engine) as connection:
            if owned_instrument(connection, user["id"], instrument_id)["archived"]:
                raise HTTPException(409)
            connection.exec_driver_sql(
                "INSERT INTO instrument_document (id,instrument_id,name,kind,digest,uploaded_at,content,fields,state) "
                "VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(instrument_id,digest) DO NOTHING",
                (uuid4().hex, instrument_id, name, kind, digest, datetime.fromtimestamp(clock(), UTC).isoformat(),
                 data, json.dumps(extraction["fields"]), "review"))
            key = connection.exec_driver_sql(
                "SELECT id FROM instrument_document WHERE instrument_id=? AND digest=? AND index_revision IS NULL",
                (instrument_id, digest)).scalar()
            if key:
                retrieval.index(connection, key, extraction)
            return present(connection.exec_driver_sql(QUERY + " AND d.instrument_id=? AND d.digest=?",
                                                       (today(), user["id"], instrument_id, digest)).mappings().one())

    @router.post("/{document_id}/index", response_model=Document)
    def build_index(document_id: str, user=Depends(writer)):
        actor = user["id"]
        with engine.connect() as db:
            row = find(db, actor, document_id)
            data = db.exec_driver_sql("SELECT content FROM instrument_document WHERE id=?", (document_id,)).scalar_one()
        extraction = json.loads(extract(bytes(data)))
        with locked_write(engine) as db:
            current = find(db, actor, document_id)
            if current["history"] != row["history"]:
                raise HTTPException(409)
            retrieval.index(db, document_id, extraction)
            return present(find(db, actor, document_id))

    @router.post("/{document_id}/ai-preview", response_model=document_ai.Result | disclosure.Preview)
    def ai_preview(document_id: str, body: document_ai.Analysis, user=Depends(writer)):
        """Send one owned file's indexed text to the chosen provider with one-time consent."""
        with locked_write(engine) as db:
            doc = find(db, user["id"], document_id)
            if doc["index_revision"] != body.revision or doc["archived"] or json.loads(doc["unreadable_pages"]):
                raise HTTPException(409)
            pages = {p: " ".join(json.loads(lines)) for p, lines in db.exec_driver_sql(
                "SELECT page,sections FROM document_passage WHERE document_id=? ORDER BY page", (document_id,))}
            provider = resolve(db, user["id"], body)
            if not pages or sum(map(len, pages.values())) > 100000:
                raise HTTPException(422)
            approved = disclosure.authorize(db, user, provider, "Analyse document text",
                                            document_ai.evidence(provider, pages), document_id, clock)
        if isinstance(approved, disclosure.Preview):
            return approved
        result = document_ai.analyze(provider, pages)
        with engine.connect() as db:
            disclosure.recheck(db, user["id"], approved)
            if find(db, user["id"], document_id)["index_revision"] != body.revision:
                raise HTTPException(409)
            seen = {" ".join(label.casefold().split()) for label, in db.exec_driver_sql(
                "SELECT label FROM instrument WHERE owner_id=?", (user["id"],))}
            for item in result.items:
                name = " ".join(item.label.casefold().split())
                item.duplicate = name in seen
                seen.add(name)
        return result

    @router.post("/{document_id}/questions", response_model=retrieval.Answer)
    def ask(document_id: str, body: retrieval.Question, user=Depends(writer)):
        """One question, one permitted file, local processing only."""
        if not body.allow_once:
            raise HTTPException(403)
        with engine.connect() as db:
            scope = retrieval.access(db, user["id"], document_id)
            if scope["index_revision"] != body.revision or scope["id"] != body.profile_id:
                raise HTTPException(409)
            pages = db.exec_driver_sql(
                "SELECT s.page,s.sections FROM document_passage s JOIN instrument_document d ON d.id=s.document_id "
                "WHERE d.id=? AND d.index_revision=? ORDER BY s.page", (document_id, body.revision)).all()
        result = retrieval.answer(scope, body.question, pages)
        with engine.connect() as db:
            if retrieval.access(db, user["id"], document_id) != scope:
                raise HTTPException(409)
        return result

    @router.get("/{document_id}/citations/{citation_id}", response_model=retrieval.Citation)
    def citation(document_id: str, citation_id: str, user=Depends(identity)):
        with engine.connect() as db:
            scope = retrieval.access(db, user["id"], document_id)
            match = re.fullmatch(r".+[.](\d{1,2})[.](\d{1,6})", citation_id)
            if not match or not scope["index_revision"]:
                raise HTTPException(404)
            page, section = map(int, match.groups())
            if retrieval.reference(scope, page, section) != citation_id:
                raise HTTPException(404)
            raw = db.exec_driver_sql(
                "SELECT s.sections FROM document_passage s JOIN instrument_document d ON d.id=s.document_id "
                "WHERE d.id=? AND s.page=? AND d.index_revision=?", (document_id, page, scope["index_revision"])).scalar()
            lines = json.loads(raw) if raw else []
            if section >= len(lines) or retrieval.access(db, user["id"], document_id) != scope:
                raise HTTPException(404)
            return retrieval.Citation(id=citation_id, page=page, text=lines[section])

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
            connection.exec_driver_sql("DELETE FROM document_passage WHERE document_id=?", (document_id,))
            history = json.loads(row["history"])
            history.append(f"{datetime.fromtimestamp(clock(), UTC).isoformat()} · {row['label']} · {row['state']}")
            connection.exec_driver_sql(
                "UPDATE instrument_document SET index_revision=NULL, unreadable_pages='[]', instrument_id=?, history=?, state='review', decision=NULL WHERE id=?",
                (body.instrument_id, json.dumps(history), document_id))
            return present(find(connection, user["id"], document_id))

    @router.delete("/{document_id}", status_code=204)
    def delete_document(document_id: str, user=Depends(writer)):
        with locked_write(engine) as connection:
            find(connection, user["id"], document_id)
            connection.exec_driver_sql("DELETE FROM instrument_document WHERE id=?", (document_id,))
        return Response(status_code=204)

    return router
