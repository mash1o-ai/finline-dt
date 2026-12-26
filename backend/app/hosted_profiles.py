"""Per-account hosted model settings with credentials encrypted at rest."""
import os

from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, SecretStr
from typing import Literal

from . import document_ai
from .families import mutation_identity


class PublicProfile(BaseModel):
    provider: Literal["openai", "claude"]
    model: str


class ProfileState(BaseModel):
    profile: PublicProfile | None


def cipher():
    try:
        return Fernet(os.environ["FINLIFE_AI_ENCRYPTION_KEY"].encode())
    except (KeyError, ValueError):
        raise HTTPException(503, "Persistent AI credentials are unavailable") from None


def saved(db, owner):
    return db.exec_driver_sql(
        "SELECT provider,model,credential FROM hosted_model WHERE owner_id=?", (owner,)
    ).mappings().first()


def resolve(db, owner, body):
    if body.api_key is not None:
        return body
    row = saved(db, owner)
    if not row or (row["provider"], row["model"]) != (body.provider, body.model):
        raise HTTPException(409, "The saved model has changed")
    try:
        bound_owner, key = cipher().decrypt(bytes(row["credential"])).decode().split("\n", 1)
        if bound_owner != owner:
            raise InvalidToken()
    except (InvalidToken, ValueError):
        raise HTTPException(503, "The saved credential cannot be read") from None
    return body.model_copy(update={"api_key": SecretStr(key)})


def router(engine, identity, origin):
    api = APIRouter(prefix="/api/v1/hosted-model", tags=["Model settings"])
    writer = mutation_identity(identity, origin)

    @api.get("", response_model=ProfileState)
    def read(user=Depends(identity)):
        with engine.connect() as db:
            row = saved(db, user["id"])
        return {"profile": {"provider": row["provider"], "model": row["model"]} if row else None}

    @api.put("", response_model=ProfileState)
    def save(body: document_ai.ProviderRequest, user=Depends(writer)):
        if body.api_key is None:
            raise HTTPException(422, "Enter the provider API key")
        encrypted = cipher().encrypt((user["id"] + "\n" + body.api_key.get_secret_value()).encode())
        with engine.begin() as db:
            db.exec_driver_sql(
                "INSERT INTO hosted_model (owner_id,provider,model,credential) VALUES (?,?,?,?) "
                "ON CONFLICT (owner_id) DO UPDATE SET provider=excluded.provider,model=excluded.model,"
                "credential=excluded.credential", (user["id"], body.provider, body.model, encrypted)
            )
        return {"profile": {"provider": body.provider, "model": body.model}}

    @api.delete("", status_code=204)
    def clear(user=Depends(writer)):
        with engine.begin() as db:
            db.exec_driver_sql("DELETE FROM hosted_model WHERE owner_id=?", (user["id"],))

    return api
