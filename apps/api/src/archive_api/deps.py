"""Request dependencies: identity, CSRF, access to workspaces and rate limits."""

from __future__ import annotations

import secrets
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from typing import Annotated

import redis
from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .crypto import hash_token
from .db import get_db
from .models import LoginSession, Membership, User, Workspace, now
from .settings import get_settings

COOKIE = "archive_session"
Db = Annotated[Session, Depends(get_db)]
_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def current_session(request: Request, db: Db) -> LoginSession:
    token = request.cookies.get(COOKIE)
    session = None
    if token:
        query = select(LoginSession).where(LoginSession.token_hash == hash_token(token))
        session = db.scalar(query)
    if session is None or session.expires_at < now():
        raise HTTPException(401, "Sign in to continue.")
    if request.method not in _SAFE_METHODS:
        sent = request.headers.get("x-csrf-token", "")
        if not secrets.compare_digest(sent.encode(), session.csrf_token.encode()):
            raise HTTPException(403, "This page is out of date. Reload it and try again.")
    return session


CurrentSession = Annotated[LoginSession, Depends(current_session)]


def current_user(session: CurrentSession) -> User:
    return session.user


CurrentUser = Annotated[User, Depends(current_user)]
ROLES = {"viewer": 0, "editor": 1, "owner": 2}


@dataclass(frozen=True, slots=True)
class Access:
    """A workspace, and what the current person may do in it."""

    workspace: Workspace
    user: User
    role: str

    @property
    def id(self) -> uuid.UUID:
        return self.workspace.id


def _access(minimum: str) -> Callable:
    def check(workspace_id: uuid.UUID, db: Db, user: CurrentUser) -> Access:
        membership = db.get(Membership, (workspace_id, user.id))
        if membership is None:  # the same answer whether or not the workspace exists
            raise HTTPException(404, "Workspace not found.")
        if ROLES[membership.role] < ROLES[minimum]:
            raise HTTPException(403, f"Only an {minimum} of this workspace can do that.")
        return Access(membership.workspace, user, membership.role)

    return check


Viewer = Annotated[Access, Depends(_access("viewer"))]
Editor = Annotated[Access, Depends(_access("editor"))]
Owner = Annotated[Access, Depends(_access("owner"))]


@lru_cache
def get_redis() -> redis.Redis:
    return redis.Redis.from_url(get_settings().redis_url)


def client_address(request: Request) -> str:
    """Entries on the left can be invented by the visitor, so count from the right.

    The web container adds the last one, and each reverse proxy in front adds one more.
    """
    forwarded = [part.strip() for part in request.headers.get("x-forwarded-for", "").split(",")]
    position = get_settings().proxies_in_front + 1
    if forwarded[0] and len(forwarded) >= position:
        return forwarded[-position]
    return request.client.host if request.client else "unknown"


def hit(name: str, key: str, limit: int, seconds: int) -> None:
    """Count one use, and refuse when the window is full."""
    client = get_redis()
    bucket = f"rate:{name}:{hash_token(key)[:32]}"
    pipeline = client.pipeline()
    pipeline.incr(bucket)
    pipeline.expire(bucket, seconds, nx=True)
    pipeline.ttl(bucket)
    count, _, remaining = pipeline.execute()
    if count > limit:
        raise HTTPException(
            429, "Too many requests. Wait a moment and try again.", {"Retry-After": str(remaining)}
        )


def limit_by_address(name: str, limit: int, seconds: int) -> Callable:
    def check(request: Request) -> None:
        hit(name, client_address(request), limit, seconds)

    return Depends(check)


def limit_by_user(name: str, limit: int, seconds: int) -> Callable:
    def check(user: CurrentUser) -> None:
        hit(name, str(user.id), limit, seconds)

    return Depends(check)
