"""Local family membership and account-bound invitations."""

import secrets
from contextlib import contextmanager
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel, Field, StringConstraints

from .storage import begin_snapshot, serialize_write

INVITATION_SECONDS = 7 * 24 * 60 * 60
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Role = Literal["admin", "member"]


class FamilyName(BaseModel):
    name: ShortText


class InviteAccount(BaseModel):
    username: ShortText


class TransferAdmin(BaseModel):
    account_id: str = Field(min_length=1, max_length=80)


class FamilySummary(BaseModel):
    id: str
    name: str
    role: Role


class FamilyMember(BaseModel):
    account_id: str
    username: str
    role: Role


class Invitation(BaseModel):
    id: str
    family_id: str
    family_name: str
    expires_at: int


class AdminInvitation(Invitation):
    username: str


FAMILY_SELECT = """
SELECT f.id, f.name, m.role FROM family AS f
JOIN family_membership AS m ON m.family_id = f.id
WHERE m.account_id = ? AND m.departed_at IS NULL
"""
INVITE_SELECT = """
SELECT i.id, i.family_id, f.name AS family_name, i.expires_at, a.username
FROM family_invitation AS i
JOIN family AS f ON f.id = i.family_id
JOIN account AS a ON a.id = i.recipient_id
WHERE i.accepted_at IS NULL AND i.revoked_at IS NULL AND i.expires_at > ?
"""


def family_scope(connection, family_id, account_id, *, admin=False):
    family = connection.exec_driver_sql(
        FAMILY_SELECT + " AND f.id = ?", (account_id, family_id),
    ).mappings().first()
    if family is None:
        raise HTTPException(404)
    if admin and family["role"] != "admin":
        raise HTTPException(403)
    return family


@contextmanager
def locked_write(engine):
    # Acquire the writer slot before reading membership or invitation state.
    with engine.begin() as connection:
        serialize_write(connection)
        yield connection


def check_origin(request, preview_origin):
    if request.app.state.hosted:
        expected = f"https://{request.url.netloc}"
    else:
        expected = preview_origin or str(request.base_url).rstrip("/")
    origin = request.headers.get("origin")
    if (origin or preview_origin or request.app.state.hosted) and origin != expected:
        raise HTTPException(403)


def mutation_identity(identity, preview_origin):
    def write_identity(request: Request, token: str = Header(default="", alias="X-CSRF-Token")):
        user = identity(request)
        check_origin(request, preview_origin)
        if not secrets.compare_digest(token.encode(), user["csrf_token"].encode()):
            raise HTTPException(403)
        return user

    return write_identity


def family_router(engine, identity, clock, preview_origin):
    router = APIRouter(prefix="/api/v1", tags=["Families"])
    write_identity = mutation_identity(identity, preview_origin)

    @router.get("/families", response_model=list[FamilySummary])
    def families(user=Depends(identity)):
        with engine.connect() as connection:
            return connection.exec_driver_sql(
                FAMILY_SELECT + " ORDER BY f.name, f.id", (user["id"],),
            ).mappings().all()

    @router.post("/families", response_model=FamilySummary, status_code=201)
    def create_family(body: FamilyName, user=Depends(write_identity)):
        family_id = uuid4().hex
        with locked_write(engine) as connection:
            connection.exec_driver_sql("INSERT INTO family VALUES (?, ?)", (family_id, body.name))
            connection.exec_driver_sql(
                "INSERT INTO family_membership (family_id, account_id, role, joined_at) "
                "VALUES (?, ?, 'admin', ?)", (family_id, user["id"], int(clock())),
            )
        return {"id": family_id, "name": body.name, "role": "admin"}

    @router.get("/families/{family_id}", response_model=FamilySummary)
    def get_family(family_id: str, user=Depends(identity)):
        with engine.connect() as connection:
            return family_scope(connection, family_id, user["id"])

    @router.get("/families/{family_id}/members", response_model=list[FamilyMember])
    def members(family_id: str, user=Depends(identity)):
        with engine.connect() as connection:
            begin_snapshot(connection)
            family_scope(connection, family_id, user["id"], admin=True)
            return connection.exec_driver_sql(
                "SELECT a.id AS account_id, a.username, m.role FROM family_membership AS m "
                "JOIN account AS a ON a.id = m.account_id "
                "WHERE m.family_id = ? AND m.departed_at IS NULL ORDER BY a.username",
                (family_id,),
            ).mappings().all()

    @router.get("/invitations", response_model=list[Invitation])
    def inbox(user=Depends(identity)):
        with engine.connect() as connection:
            return connection.exec_driver_sql(
                INVITE_SELECT + " AND i.recipient_id = ? ORDER BY i.expires_at, i.id",
                (int(clock()), user["id"]),
            ).mappings().all()

    @router.get("/families/{family_id}/invitations", response_model=list[AdminInvitation])
    def list_invitations(family_id: str, user=Depends(identity)):
        with engine.connect() as connection:
            begin_snapshot(connection)
            family_scope(connection, family_id, user["id"], admin=True)
            return connection.exec_driver_sql(
                INVITE_SELECT + " AND i.family_id = ? ORDER BY i.expires_at, i.id",
                (int(clock()), family_id),
            ).mappings().all()

    @router.post("/families/{family_id}/invitations", response_model=AdminInvitation, status_code=201)
    def send_invitation(family_id: str, body: InviteAccount, user=Depends(write_identity)):
        with locked_write(engine) as connection:
            family = family_scope(connection, family_id, user["id"], admin=True)
            recipient = connection.exec_driver_sql(
                "SELECT id, username FROM account WHERE username = ? AND id NOT IN (SELECT account_id FROM former_member)",
                (body.username.casefold(),),
            ).first()
            if recipient is None:
                raise HTTPException(404)
            current = connection.exec_driver_sql(
                "SELECT 1 FROM family_membership WHERE family_id = ? AND account_id = ? "
                "AND departed_at IS NULL", (family_id, recipient.id),
            ).first()
            if current:
                raise HTTPException(409)
            now, invite_id = int(clock()), uuid4().hex
            expires_at = now + INVITATION_SECONDS
            connection.exec_driver_sql(
                "UPDATE family_invitation SET revoked_at = ? WHERE family_id = ? AND recipient_id = ? "
                "AND revoked_at IS NULL AND accepted_at IS NULL", (now, family_id, recipient.id),
            )
            connection.exec_driver_sql(
                "INSERT INTO family_invitation (id, family_id, recipient_id, expires_at) "
                "VALUES (?, ?, ?, ?)", (invite_id, family_id, recipient.id, expires_at),
            )
        return {"id": invite_id, "family_id": family_id, "family_name": family["name"],
                "username": recipient.username, "expires_at": expires_at}

    @router.post("/invitations/{invite_id}/accept", response_model=FamilySummary)
    def accept(invite_id: str, user=Depends(write_identity)):
        with locked_write(engine) as connection:
            invite = connection.exec_driver_sql(
                "SELECT * FROM family_invitation WHERE id = ? AND recipient_id = ?",
                (invite_id, user["id"]),
            ).first()
            if invite is None:
                raise HTTPException(404)
            now = int(clock())
            if invite.accepted_at is not None:
                active = connection.exec_driver_sql(
                    "SELECT 1 FROM family_membership WHERE family_id = ? AND account_id = ? "
                    "AND invitation_id = ? AND departed_at IS NULL",
                    (invite.family_id, user["id"], invite_id),
                ).first()
                if not active:
                    raise HTTPException(409)
            else:
                if invite.revoked_at is not None or invite.expires_at <= now:
                    raise HTTPException(409)
                result = connection.exec_driver_sql(
                    "INSERT INTO family_membership (family_id, account_id, role, joined_at, invitation_id) "
                    "VALUES (?, ?, 'member', ?, ?) ON CONFLICT(family_id, account_id) DO UPDATE SET "
                    "role = excluded.role, joined_at = excluded.joined_at, departed_at = NULL, "
                    "invitation_id = excluded.invitation_id WHERE family_membership.departed_at IS NOT NULL",
                    (invite.family_id, user["id"], now, invite_id),
                )
                if result.rowcount != 1:
                    raise HTTPException(409)
                connection.exec_driver_sql(
                    "UPDATE family_invitation SET accepted_at = ? WHERE id = ?", (now, invite_id),
                )
            return family_scope(connection, invite.family_id, user["id"])

    @router.delete("/invitations/{invite_id}", status_code=204)
    def revoke(invite_id: str, user=Depends(write_identity)):
        with locked_write(engine) as connection:
            invite = connection.exec_driver_sql(
                "SELECT family_id, accepted_at FROM family_invitation WHERE id = ?", (invite_id,),
            ).first()
            if invite is None:
                raise HTTPException(404)
            family_scope(connection, invite.family_id, user["id"], admin=True)
            if invite.accepted_at is not None:
                raise HTTPException(409)
            connection.exec_driver_sql(
                "UPDATE family_invitation SET revoked_at = ? WHERE id = ? AND revoked_at IS NULL",
                (int(clock()), invite_id),
            )
        return Response(status_code=204)

    @router.delete("/families/{family_id}/members/{account_id}", status_code=204)
    def depart(family_id: str, account_id: str, user=Depends(write_identity)):
        from .family_planning import end_planning_membership
        with locked_write(engine) as connection:
            family_scope(connection, family_id, user["id"], admin=account_id != user["id"])
            member = family_scope(connection, family_id, account_id)
            if member["role"] == "admin":
                raise HTTPException(409)
            connection.exec_driver_sql(
                "UPDATE family_membership SET departed_at = ? WHERE family_id = ? AND account_id = ?",
                (int(clock()), family_id, account_id),
            )
            end_planning_membership(connection, family_id, account_id, user["id"], clock)
        return Response(status_code=204)

    @router.post("/families/{family_id}/admin-transfer", response_model=FamilySummary)
    def transfer(family_id: str, body: TransferAdmin, user=Depends(write_identity)):
        with locked_write(engine) as connection:
            family_scope(connection, family_id, user["id"], admin=True)
            target = family_scope(connection, family_id, body.account_id)
            if target["role"] != "member":
                raise HTTPException(409)
            connection.exec_driver_sql(
                "UPDATE family_membership SET role = 'member' WHERE family_id = ? AND account_id = ?",
                (family_id, user["id"]),
            )
            connection.exec_driver_sql(
                "UPDATE family_membership SET role = 'admin' WHERE family_id = ? AND account_id = ?",
                (family_id, body.account_id),
            )
            return family_scope(connection, family_id, user["id"])

    return router
