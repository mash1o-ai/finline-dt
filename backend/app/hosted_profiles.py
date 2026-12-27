"""Per-account hosted model settings with credentials encrypted at rest."""
from http.client import HTTPException as HTTPExceptionFromProvider
import os
import json

from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, SecretStr
from typing import Literal

from . import document_ai, disclosure
from secrets import token_hex
from .families import locked_write, mutation_identity


class PublicProfile(BaseModel):
    provider: Literal["openai", "claude"]
    model: str
    base_url: str | None = None


class ProfileState(BaseModel):
    profile: PublicProfile | None


class ConnectionCheck(BaseModel):
    result: Literal["connected", "credentials", "endpoint", "quota", "format", "timeout", "unavailable"]


def check_connection(profile):
    try:
        reply = document_ai.provider_json(
            profile, "Return only a JSON object.", 'Reply with exactly {"status":"ok"}.', token_limit=128
        )
        return ConnectionCheck(result="connected" if reply == {"status": "ok"} else "format")
    except document_ai.ProviderRejected as exc:
        result = {401: "credentials", 403: "credentials", 404: "endpoint", 429: "quota",
                  400: "format", 422: "format"}.get(exc.status, "unavailable")
    except TimeoutError:
        result = "timeout"
    except (json.JSONDecodeError, KeyError, IndexError, TypeError, StopIteration):
        result = "format"
    except (OSError, ValueError, HTTPExceptionFromProvider):
        result = "unavailable"
    return ConnectionCheck(result=result)


def cipher():
    try:
        return Fernet(os.environ["FINLIFE_AI_ENCRYPTION_KEY"].encode())
    except (KeyError, ValueError):
        raise HTTPException(503, "Persistent AI credentials are unavailable") from None


def saved(db, owner):
    return db.exec_driver_sql(
        "SELECT provider,model,credential FROM hosted_model WHERE owner_id=?", (owner,)
    ).mappings().first()


def unpack(row, owner):
    try:
        raw = cipher().decrypt(bytes(row["credential"])).decode()
        if raw.startswith("["):
            identity, provider, model, base, key = json.loads(raw)
            if (identity, provider, model) != (owner, row["provider"], row["model"]):
                raise InvalidToken()
            return base, key
        # Old credentials can only use the original official endpoint.
        identity, key = raw.split("\n", 1)
        if identity != owner:
            raise InvalidToken()
        return None, key
    except (InvalidToken, ValueError):
        raise HTTPException(503, "The saved credential cannot be read") from None


def resolve(db, owner, body):
    if body.api_key is not None:
        return body
    row = saved(db, owner)
    if not row or (row["provider"], row["model"]) != (body.provider, body.model):
        raise HTTPException(409, "The saved model has changed")
    base, key = unpack(row, owner)
    if base != body.base_url:
        raise HTTPException(409, "The saved endpoint has changed")
    return body.model_copy(update={"api_key": SecretStr(key)})


def router(engine, identity, origin):
    api = APIRouter(prefix="/api/v1/hosted-model", tags=["Model settings"])
    writer = mutation_identity(identity, origin)

    @api.get("/mode", response_model=disclosure.Mode)
    def read_mode(user=Depends(identity)):
        with engine.connect() as db:
            return {"mode": disclosure.mode(db, user["id"])}

    @api.put("/mode", response_model=disclosure.Mode)
    def set_mode(body: disclosure.Mode, user=Depends(writer)):
        """Change processing preference and revoke any outstanding approval."""
        with locked_write(engine) as db:
            db.exec_driver_sql(
                "INSERT INTO ai_control(owner_id,mode,version) VALUES (?,?,?) ON CONFLICT(owner_id) "
                "DO UPDATE SET mode=excluded.mode,version=excluded.version,pending=NULL,expires=NULL",
                (user["id"], body.mode, token_hex(16)))
            db.exec_driver_sql("DELETE FROM model_consent WHERE profile_id IN "
                               "(SELECT id FROM model_profile WHERE owner_id=?)", (user["id"],))
            db.exec_driver_sql("UPDATE model_profile SET access_version=access_version+1 WHERE owner_id=?",
                               (user["id"],))
        return body

    @api.delete("/preview", status_code=204)
    def cancel_preview(user=Depends(writer)):
        """Withdraw the outstanding disclosure for this account."""
        with locked_write(engine) as db:
            db.exec_driver_sql("UPDATE ai_control SET pending=NULL,expires=NULL WHERE owner_id=?", (user["id"],))

    @api.post("/test", response_model=ConnectionCheck)
    def test_connection(body: document_ai.ProviderRequest, user=Depends(writer)):
        """Send one fixed JSON challenge without financial context or changes to the saved profile."""
        with engine.connect() as db:
            if not body.allow_once or body.preview_only or disclosure.mode(db, user["id"]) != "hosted":
                raise HTTPException(403)
            profile = resolve(db, user["id"], body)
        return check_connection(profile)

    @api.get("", response_model=ProfileState, response_model_exclude_unset=True)
    def read(user=Depends(identity)):
        with engine.connect() as db:
            row = saved(db, user["id"])
        if not row:
            return {"profile": None}
        base, _ = unpack(row, user["id"])
        return {"profile": dict(provider=row["provider"], model=row["model"], **({"base_url": base} if base else {}))}

    @api.put("", response_model=ProfileState, response_model_exclude_unset=True)
    def save(body: document_ai.ProviderRequest, user=Depends(writer)):
        if body.api_key is None:
            raise HTTPException(422, "Enter the provider API key")
        encrypted = cipher().encrypt(json.dumps([
            user["id"], body.provider, body.model, body.base_url, body.api_key.get_secret_value()
        ]).encode())
        with locked_write(engine) as db:
            disclosure.invalidate(db, user["id"])
            db.exec_driver_sql(
                "INSERT INTO hosted_model (owner_id,provider,model,credential) VALUES (?,?,?,?) "
                "ON CONFLICT (owner_id) DO UPDATE SET provider=excluded.provider,model=excluded.model,"
                "credential=excluded.credential", (user["id"], body.provider, body.model, encrypted)
            )
        return {"profile": dict(provider=body.provider, model=body.model, **({"base_url": body.base_url} if body.base_url else {}))}

    @api.delete("", status_code=204)
    def clear(user=Depends(writer)):
        with locked_write(engine) as db:
            disclosure.invalidate(db, user["id"])
            db.exec_driver_sql("DELETE FROM hosted_model WHERE owner_id=?", (user["id"],))

    return api
