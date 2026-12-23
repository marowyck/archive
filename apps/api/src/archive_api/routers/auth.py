from __future__ import annotations

from datetime import timedelta
from typing import Any

from fastapi import APIRouter, HTTPException, Response
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..crypto import hash_password, hash_token, new_token, verify_password
from ..deps import COOKIE, CurrentSession, CurrentUser, Db, hit, limit_by_address, limit_by_user
from ..models import LoginSession, Membership, User, Workspace, now
from ..schemas import AccountDelete, Login, PasswordChange, ProfileUpdate, Register
from ..services.workspaces import delete_workspace
from ..settings import get_settings

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/config")
def config() -> dict[str, bool]:
    settings = get_settings()
    return {"registration": settings.allow_registration}


@router.post(
    "/register",
    status_code=201,
    dependencies=[limit_by_address("register", get_settings().registrations_per_hour, 3600)],
)
def register(body: Register, response: Response, db: Db) -> dict[str, Any]:
    if not get_settings().allow_registration:
        raise HTTPException(403, "Registration is closed on this server.")
    user = User(name=body.name, email=body.email, password_hash=hash_password(body.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError as error:
        raise HTTPException(409, "An account with this email already exists.") from error
    return start_session(db, user, response)


@router.post("/login", dependencies=[limit_by_address("login", 30, 900)])
def login(body: Login, response: Response, db: Db) -> dict[str, Any]:
    hit("login-email", body.email, 10, 900)
    user = db.scalar(select(User).where(User.email == body.email))
    if not verify_password(body.password, user.password_hash if user else None) or user is None:
        raise HTTPException(401, "Email or password is incorrect.")
    return start_session(db, user, response)


@router.post("/logout", status_code=204)
def logout(session: CurrentSession, response: Response, db: Db) -> None:
    db.delete(session)
    db.commit()
    response.delete_cookie(COOKIE, path="/")


@router.get("/me")
def me(session: CurrentSession) -> dict[str, Any]:
    return _me(session.user, session)


@router.patch("/me")
def update_profile(body: ProfileUpdate, session: CurrentSession, db: Db) -> dict[str, Any]:
    session.user.name = body.name
    db.commit()
    return _me(session.user, session)


@router.post("/password", status_code=204, dependencies=[limit_by_user("password", 10, 900)])
def change_password(body: PasswordChange, session: CurrentSession, db: Db) -> None:
    user = session.user
    if not verify_password(body.current, user.password_hash):
        raise HTTPException(400, "Your current password is incorrect.")
    user.password_hash = hash_password(body.new)
    others = LoginSession.user_id == user.id, LoginSession.id != session.id
    db.execute(delete(LoginSession).where(*others))
    db.commit()


@router.post("/delete-account", status_code=204)
def delete_account(body: AccountDelete, user: CurrentUser, response: Response, db: Db) -> None:
    if body.email != user.email:
        raise HTTPException(400, "The email does not match this account.")
    owned = select(Workspace).join(Membership).where(
        Membership.user_id == user.id, Membership.role == "owner"
    )  # fmt: skip
    for workspace in db.scalars(owned).all():
        others = select(Membership.user_id).where(
            Membership.workspace_id == workspace.id,
            Membership.role == "owner",
            Membership.user_id != user.id,
        )
        if db.scalar(others.limit(1)) is None:
            delete_workspace(db, workspace)
    db.delete(user)
    db.commit()
    response.delete_cookie(COOKIE, path="/")


def start_session(db: Session, user: User, response: Response) -> dict[str, Any]:
    settings = get_settings()
    token = new_token()
    lifetime = timedelta(days=settings.session_days)
    session = LoginSession(
        user_id=user.id, token_hash=hash_token(token), csrf_token=new_token(),
        expires_at=now() + lifetime,
    )  # fmt: skip
    db.execute(delete(LoginSession).where(LoginSession.expires_at < now()))
    db.add(session)
    db.commit()
    response.set_cookie(
        COOKIE, token, max_age=int(lifetime.total_seconds()), httponly=True, samesite="lax",
        secure=settings.secure_cookies, path="/",
    )  # fmt: skip
    return _me(user, session)


def _me(user: User, session: LoginSession) -> dict[str, Any]:
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "csrf_token": session.csrf_token,
    }
