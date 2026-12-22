from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any

from fastapi import APIRouter, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..crypto import hash_token, new_token
from ..deps import CurrentUser, Db, Owner, Viewer, limit_by_user
from ..models import Invitation, Membership, Workspace, now
from ..schemas import (
    InvitationCreate,
    RoleChange,
    WorkspaceCreate,
    WorkspaceUpdate,
    workspace_out,
)
from ..services.workspaces import delete_workspace
from ..settings import get_settings

router = APIRouter(tags=["workspaces"])


@router.get("/workspaces")
def list_workspaces(user: CurrentUser, db: Db) -> list[dict[str, Any]]:
    mine = select(Membership).where(Membership.user_id == user.id).order_by(Membership.created_at)
    return [workspace_out(m.workspace, m.role) for m in db.scalars(mine)]


@router.post("/workspaces", status_code=201, dependencies=[limit_by_user("workspaces", 60, 3600)])
def create_workspace(body: WorkspaceCreate, user: CurrentUser, db: Db) -> dict[str, Any]:
    workspace = Workspace(**body.model_dump())
    db.add(workspace)
    db.flush()
    db.add(Membership(workspace_id=workspace.id, user_id=user.id, role="owner"))
    db.commit()
    return workspace_out(workspace, "owner")


@router.get("/workspaces/{workspace_id}")
def get_workspace(access: Viewer) -> dict[str, Any]:
    return workspace_out(access.workspace, access.role)


@router.patch("/workspaces/{workspace_id}")
def update_workspace(body: WorkspaceUpdate, access: Owner, db: Db) -> dict[str, Any]:
    for name, value in body.model_dump(exclude_none=True).items():
        setattr(access.workspace, name, value)
    db.commit()
    return workspace_out(access.workspace, access.role)


@router.delete("/workspaces/{workspace_id}", status_code=204)
def remove_workspace(access: Owner, db: Db) -> None:
    delete_workspace(db, access.workspace)


@router.get("/workspaces/{workspace_id}/members")
def list_members(access: Viewer, db: Db) -> list[dict[str, Any]]:
    query = (
        select(Membership)
        .where(Membership.workspace_id == access.id)
        .order_by(Membership.created_at)
    )
    return [
        {"user_id": m.user_id, "name": m.user.name, "email": m.user.email, "role": m.role}
        for m in db.scalars(query)
    ]


@router.patch("/workspaces/{workspace_id}/members/{user_id}", status_code=204)
def change_role(user_id: uuid.UUID, body: RoleChange, access: Owner, db: Db) -> None:
    member = _member(db, access.id, user_id)
    if member.role == "owner" and body.role != "owner":
        _keep_an_owner(db, access.id)
    member.role = body.role
    db.commit()


@router.delete("/workspaces/{workspace_id}/members/{user_id}", status_code=204)
def remove_member(user_id: uuid.UUID, access: Viewer, db: Db) -> None:
    """Owners remove people, and anyone can leave."""
    if user_id != access.user.id and access.role != "owner":
        raise HTTPException(403, "Only an owner of this workspace can do that.")
    member = _member(db, access.id, user_id)
    if member.role == "owner":
        _keep_an_owner(db, access.id)
    db.delete(member)
    db.commit()


@router.get("/workspaces/{workspace_id}/invitations")
def list_invitations(access: Owner, db: Db) -> list[dict[str, Any]]:
    query = select(Invitation).where(
        Invitation.workspace_id == access.id, Invitation.expires_at > now()
    )
    return [
        {"id": i.id, "role": i.role, "created_at": i.created_at, "expires_at": i.expires_at}
        for i in db.scalars(query.order_by(Invitation.created_at.desc()))
    ]


@router.post("/workspaces/{workspace_id}/invitations", status_code=201)
def create_invitation(body: InvitationCreate, access: Owner, db: Db) -> dict[str, Any]:
    token, settings = new_token(), get_settings()
    invitation = Invitation(
        workspace_id=access.id,
        created_by=access.user.id,
        role=body.role,
        token_hash=hash_token(token),
        expires_at=now() + timedelta(days=settings.invitation_days),
    )
    db.add(invitation)
    db.commit()
    # Shown once. After the # so the address never reaches a server log.
    return {"id": invitation.id, "url": f"{settings.public_url.rstrip('/')}/join#{token}"}


@router.delete("/workspaces/{workspace_id}/invitations/{invitation_id}", status_code=204)
def revoke_invitation(invitation_id: uuid.UUID, access: Owner, db: Db) -> None:
    invitation = db.get(Invitation, invitation_id)
    if invitation is None or invitation.workspace_id != access.id:
        raise HTTPException(404, "Invitation not found.")
    db.delete(invitation)
    db.commit()


@router.post("/invitations/{token}/accept", dependencies=[limit_by_user("join", 20, 3600)])
def accept_invitation(token: str, user: CurrentUser, db: Db) -> dict[str, Any]:
    query = select(Invitation).where(Invitation.token_hash == hash_token(token)).with_for_update()
    invitation = db.scalar(query)
    if invitation is None or invitation.expires_at < now():
        raise HTTPException(404, "This invitation was already used or has expired.")
    workspace = invitation.workspace
    member = db.get(Membership, (workspace.id, user.id))
    if member is None:
        member = Membership(workspace_id=workspace.id, user_id=user.id, role=invitation.role)
        db.add(member)
        db.delete(invitation)
        db.commit()
    return workspace_out(workspace, member.role)


def _member(db: Session, workspace_id: uuid.UUID, user_id: uuid.UUID) -> Membership:
    member = db.get(Membership, (workspace_id, user_id))
    if member is None:
        raise HTTPException(404, "Member not found.")
    return member


def _keep_an_owner(db: Session, workspace_id: uuid.UUID) -> None:
    # Locked, so two owners leaving together cannot both succeed.
    db.execute(select(Workspace.id).where(Workspace.id == workspace_id).with_for_update())
    query = select(func.count()).where(
        Membership.workspace_id == workspace_id, Membership.role == "owner"
    )
    if (db.scalar(query) or 0) < 2:
        raise HTTPException(409, "A workspace needs at least one owner.")
