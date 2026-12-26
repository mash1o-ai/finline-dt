"""Bounded local evidence retrieval. Document text is never executed."""
import json
import re
from uuid import uuid4

from . import disclosure
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field


from .local_vectors import vectors


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=400)
    profile_id: str
    revision: str
    allow_once: bool = Field(strict=True)


class Citation(BaseModel):
    id: str
    page: int
    text: str


class Answer(BaseModel):
    model: str
    document: str
    summary: str
    citations: list[Citation]
    missing: list[str]
    conflicts: list[str]
    incomplete_pages: list[int]


def index(db, key, extraction):
    db.exec_driver_sql("DELETE FROM document_passage WHERE document_id=?", (key,))
    db.exec_driver_sql("INSERT INTO document_passage (document_id,page,sections,vectors) VALUES (?,?,?,?)",
                       [(key, i, json.dumps(lines), json.dumps(vectors(lines))) for i, lines in enumerate(extraction["pages"], 1)])
    db.exec_driver_sql("UPDATE instrument_document SET index_revision=?, unreadable_pages=? WHERE id=?",
                       (uuid4().hex, json.dumps(extraction["incomplete"]), key))


def access(db, actor, key):
    disclosure.require_local(db, actor)
    row = db.exec_driver_sql(
        "SELECT d.name,d.index_revision,d.unreadable_pages,p.id,p.model,p.access_version "
        "FROM instrument_document d JOIN instrument i ON i.id=d.instrument_id "
        "LEFT JOIN model_profile p ON p.owner_id=i.owner_id AND p.status='active' "
        "WHERE d.id=? AND i.owner_id=?", (key, actor)).mappings().first()
    if row is None:
        raise HTTPException(404)
    if not row["id"] or row["model"] not in ("brief", "detailed"):
        raise HTTPException(403)
    return dict(row)


def reference(scope, page, section):
    return f"{scope['index_revision']}.{scope['id']}.{scope['access_version']}.{page}.{section}"


TOPICS = {
    "EMI": r"\b(?:emis?|monthly instal[l]?ments?)\b",
    "Early closure fee": r"\b(?:early[ -]clos(?:ure|ing)|foreclosure|pre[ -]?payment|pre[ -]?closure)\b",
    "Interest rate": r"\b(?:interest rate|rate of interest|apr)\b",
    "Balance": r"\b(?:balance|outstanding)\b",
    "Tenure": r"\b(?:tenure|loan term)\b",
    "Principal": r"\bprincipal\b",
    "Premium": r"\bpremiums?\b",
    "Maturity": r"\bmatur(?:ity|es?)\b",
    "Due date": r"\bdue (?:date|on)\b",
}


def answer(scope, question, pages):
    topics = {name: pattern for name, pattern in TOPICS.items() if re.search(pattern, question, re.I)}
    if "Early closure fee" not in topics and re.search(r"\b(fees?|charges?|penalties)\b", question, re.I):
        topics["Fees"] = r"\b(fees?|charges?|penalties)\b"
    if not topics:
        terms = set(re.findall(r"\w{3,}", question.lower())) - set(
            "what when where which does this the are for and with how much document tell about please".split())
        if terms:
            topics["Matching text"] = None
    citations = {}
    missing, conflicts = [], []
    summaries = []
    lines = [(page, n, text) for page, sections in pages for n, text in enumerate(json.loads(sections))]
    for name, pattern in topics.items():
        found = {}
        match = re.compile(pattern, re.I) if pattern else None
        for page, n, text in lines:
            if not (match.search(text) if match else terms.issubset(re.findall(r"\w+", text.lower()))):
                continue
            if name == "Early closure fee" and not re.search(r"\b(fees?|charges?|penalt(?:y|ies))\b", text, re.I):
                continue
            if name != "Matching text" and (not re.search(r"\d|\bnil\b|\bno (?:fee|charge)|\bwaived\b", text, re.I)
                                            or re.search(r"\b(unknown|unreadable)\b", text, re.I)):
                continue
            found.setdefault(text.casefold(), (page, n, text))
            if len(found) == 4:
                break
        if not found:
            missing.append(name)
            continue
        if len(found) > 1 and name != "Matching text":
            conflicts.append(name)
        else:
            summaries.append(f"{name} — {next(iter(found.values()))[2]}")
        for page, n, text in found.values():
            ref = reference(scope, page, n)
            citations[ref] = Citation(id=ref, page=page, text=text)
    summary = " • ".join(summaries) or ("Compare the cited lines." if citations else "No supporting passage found.")
    if scope["model"] == "detailed":
        summary += f" Found {len(citations)} cited passages. Check the original before changing a record."
    return Answer(model=scope["model"], document=scope["name"], summary=summary,
                  citations=list(citations.values()), missing=missing, conflicts=conflicts,
                  incomplete_pages=json.loads(scope["unreadable_pages"]))
