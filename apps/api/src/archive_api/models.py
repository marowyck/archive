"""Database schema."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def now() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    type_annotation_map = {
        datetime: DateTime(timezone=True),
        dict[str, Any]: JSONB,
        list[Any]: JSONB,
    }


class Identified:
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = mapped_column(default=now)


def _cascade(target: str) -> ForeignKey:
    return ForeignKey(target, ondelete="CASCADE")


def _keep(target: str) -> ForeignKey:
    return ForeignKey(target, ondelete="SET NULL")


class User(Identified, Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(254), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    password_hash: Mapped[str] = mapped_column(String(255))


class LoginSession(Identified, Base):
    __tablename__ = "sessions"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    csrf_token: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime]
    user: Mapped[User] = relationship()


class Workspace(Identified, Base):
    __tablename__ = "workspaces"

    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(String(500), default="")
    color: Mapped[str] = mapped_column(String(20), default="lavender")
    mark: Mapped[str] = mapped_column(String(20), default="orbit")


class Membership(Base):
    __tablename__ = "memberships"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, _cascade("workspaces.id"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, _cascade("users.id"), primary_key=True, index=True
    )
    role: Mapped[str] = mapped_column(String(10))  # viewer, editor or owner
    created_at: Mapped[datetime] = mapped_column(default=now)
    user: Mapped[User] = relationship()
    workspace: Mapped[Workspace] = relationship()


class Invitation(Identified, Base):
    """A link that works once. Only its hash is stored."""

    __tablename__ = "invitations"

    workspace_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("workspaces.id"), index=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, _keep("users.id"))
    role: Mapped[str] = mapped_column(String(10))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime]
    workspace: Mapped[Workspace] = relationship()


class Document(Identified, Base):
    """What people see in the library. Its content lives in versions."""

    __tablename__ = "documents"
    __table_args__ = (Index("ix_documents_tags", "tags", postgresql_using="gin"),)

    workspace_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("workspaces.id"), index=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, _keep("users.id"))
    source: Mapped[str] = mapped_column(String(10))  # upload, web or note
    kind: Mapped[str] = mapped_column(String(10))
    title: Mapped[str] = mapped_column(String(300))
    title_edited: Mapped[bool] = mapped_column(default=False)
    author: Mapped[str] = mapped_column(String(300), default="")
    category: Mapped[str] = mapped_column(String(60), default="")
    tags: Mapped[list[str]] = mapped_column(ARRAY(String(40)), default=list)
    published: Mapped[str] = mapped_column(String(10), default="")  # YYYY-MM-DD, as found
    url: Mapped[str | None] = mapped_column(String(2000))
    updated_at: Mapped[datetime] = mapped_column(default=now)
    # The newest version that finished. Searches and answers only read this one.
    current_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("versions.id", ondelete="SET NULL", use_alter=True, name="fk_current")
    )
    current: Mapped[Version | None] = relationship(foreign_keys=[current_id], post_update=True)


class Version(Identified, Base):
    __tablename__ = "versions"
    __table_args__ = (UniqueConstraint("document_id", "number"),)

    document_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("documents.id"), index=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, _keep("users.id"))
    number: Mapped[int]
    status: Mapped[str] = mapped_column(String(12), index=True)
    error: Mapped[str] = mapped_column(Text, default="")
    digest: Mapped[str | None] = mapped_column(String(64), index=True)  # SHA-256
    size: Mapped[int] = mapped_column(BigInteger, default=0)
    filename: Mapped[str] = mapped_column(String(300), default="")
    kind: Mapped[str] = mapped_column(String(10))
    media_type: Mapped[str] = mapped_column(String(120), default="")
    pages: Mapped[int | None]
    words: Mapped[int] = mapped_column(default=0)
    language: Mapped[str] = mapped_column(String(5), default="")
    text: Mapped[str] = mapped_column(Text, default="", deferred=True)
    details: Mapped[dict[str, Any]] = mapped_column(default=dict)  # what the file says about itself
    warnings: Mapped[list[Any]] = mapped_column(default=list)
    engine: Mapped[str] = mapped_column(String(20), default="")
    updated_at: Mapped[datetime] = mapped_column(default=now)
    finished_at: Mapped[datetime | None]
    document: Mapped[Document] = relationship(foreign_keys=[document_id])
    steps: Mapped[list[Step]] = relationship(order_by="Step.position", viewonly=True)


class Step(Base):
    """One stage of the pipeline for one version, with what happened in it."""

    __tablename__ = "steps"

    version_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("versions.id"), primary_key=True)
    name: Mapped[str] = mapped_column(String(12), primary_key=True)
    position: Mapped[int]
    status: Mapped[str] = mapped_column(String(10))  # running, done, skipped or failed
    attempts: Mapped[int] = mapped_column(default=1)
    started_at: Mapped[datetime] = mapped_column(default=now)
    duration_ms: Mapped[int | None]
    error: Mapped[str] = mapped_column(Text, default="")
    detail: Mapped[dict[str, Any]] = mapped_column(default=dict)


class Block(Base):
    __tablename__ = "blocks"
    __table_args__ = (UniqueConstraint("version_id", "position"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    version_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("versions.id"))
    position: Mapped[int]
    kind: Mapped[str] = mapped_column(String(10))
    level: Mapped[int]
    text: Mapped[str] = mapped_column(Text)
    page: Mapped[int | None]
    location: Mapped[str] = mapped_column(String(200))
    section: Mapped[list[Any]]
    rows: Mapped[list[Any] | None]
    lines: Mapped[list[Any]]  # where each line sits on its page
    start: Mapped[int]
    end: Mapped[int]


class Collection(Identified, Base):
    __tablename__ = "collections"

    workspace_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("workspaces.id"), index=True)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, _cascade("collections.id"))
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(String(500), default="")


class CollectionDocument(Base):
    __tablename__ = "collection_documents"

    collection_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, _cascade("collections.id"), primary_key=True
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, _cascade("documents.id"), primary_key=True, index=True
    )
