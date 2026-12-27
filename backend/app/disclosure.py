"""Owner choice and single-use hosted disclosures. Never store the payload."""
import hashlib
import json
import secrets
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict


class Mode(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["local", "hosted", "disabled"]


class Preview(BaseModel):
    base_url: str | None = None
    provider: str
    model: str
    purpose: str
    evidence: dict
    approval: str
    expires_in_seconds: int


def mode(db, owner):
    return db.exec_driver_sql("SELECT mode FROM ai_control WHERE owner_id=?", (owner,)).scalar() or "local"


def require_local(db, owner):
    if mode(db, owner) != "local":
        raise HTTPException(403)


def invalidate(db, owner):
    db.exec_driver_sql("UPDATE ai_control SET pending=NULL, expires=NULL, version=? WHERE owner_id=?",
                       (secrets.token_hex(16), owner))


def version(db, owner):
    return db.exec_driver_sql("SELECT version FROM ai_control WHERE owner_id=? AND mode='hosted'",
                              (owner,)).scalar()


def authorize(db, user, body, purpose, payload, revision, clock):
    owner = user["id"]
    if not (body.preview_only or body.allow_once) or (body.preview_only and (body.allow_once or body.approval)):
        raise HTTPException(403)
    token = secrets.token_urlsafe(32) if body.preview_only else body.approval
    if not token:
        raise HTTPException(403)
    binding = [token, owner, user["csrf_token"], body.api_key.get_secret_value(), purpose, revision,
               body.model_dump(exclude={"api_key", "allow_once", "approval", "preview_only"}), payload]
    fingerprint = hashlib.sha256(json.dumps(binding, sort_keys=True, default=str).encode()).hexdigest()
    current = version(db, owner)
    if not current:
        raise HTTPException(403)
    now = int(clock())
    if body.preview_only:
        db.exec_driver_sql("UPDATE ai_control SET pending=?,expires=? WHERE owner_id=?",
                           (fingerprint, now + 300, owner))
        return Preview(base_url=body.base_url, provider=body.provider, model=body.model, purpose=purpose, evidence=payload,
                       approval=token, expires_in_seconds=300)
    consumed = db.exec_driver_sql(
        "UPDATE ai_control SET pending=NULL,expires=NULL WHERE owner_id=? AND pending=? AND expires>?",
        (owner, fingerprint, now))
    if consumed.rowcount != 1:
        raise HTTPException(409)
    return current


def recheck(db, owner, approved):
    if version(db, owner) != approved:
        raise HTTPException(409)
