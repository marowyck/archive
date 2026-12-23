"""Database schema."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

import numpy as np
from pgvector.sqlalchemy import Vector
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
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TSVECTOR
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


DEFAULT_CHUNKING = {"strategy": "structural", "size": 320, "overlap": 40}


class Workspace(Identified, Base):
    __tablename__ = "workspaces"

    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(String(500), default="")
    color: Mapped[str] = mapped_column(String(20), default="lavender")
    mark: Mapped[str] = mapped_column(String(20), default="orbit")
    # How new documents are split. Only documents processed after a change use it.
    chunking: Mapped[dict[str, Any]] = mapped_column(default=lambda: dict(DEFAULT_CHUNKING))
    # The vectors that searches read. It changes only when every document has the new ones.
    space_id: Mapped[int | None] = mapped_column(_keep("embedding_spaces.id"))
    # Read every new document for the graph, not only the ones that somebody asks for.
    graph_automatic: Mapped[bool] = mapped_column(default=False)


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
    chunking: Mapped[dict[str, Any]] = mapped_column(
        default=dict
    )  # what its passages were made with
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


class Chunk(Base):
    """A passage: what searches find and what answers cite."""

    __tablename__ = "chunks"
    __table_args__ = (
        UniqueConstraint("version_id", "position"),
        Index("ix_chunks_search", "search", postgresql_using="gin"),
        Index("ix_chunks_digest", "workspace_id", "digest"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    workspace_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("workspaces.id"))
    version_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("versions.id"))
    position: Mapped[int]
    kind: Mapped[str] = mapped_column(String(10))  # text, table or reference
    text: Mapped[str] = mapped_column(Text)  # exactly versions.text[start:end]
    context: Mapped[str] = mapped_column(Text, default="")  # header of a table that was split
    section: Mapped[list[Any]]
    page: Mapped[int | None]
    last_page: Mapped[int | None]
    location: Mapped[str] = mapped_column(String(200))
    start: Mapped[int]
    end: Mapped[int]
    tokens: Mapped[int]
    config: Mapped[str] = mapped_column(String(20))  # text search configuration of its language
    digest: Mapped[str] = mapped_column(String(64))  # of what was turned into a vector
    search: Mapped[Any] = mapped_column(TSVECTOR, deferred=True)
    version: Mapped[Version] = relationship()


class EmbeddingSpace(Base):
    """Vectors can only be compared inside one space: the same model and the same size."""

    __tablename__ = "embedding_spaces"
    __table_args__ = (UniqueConstraint("provider", "model", "dimensions"),)

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    provider: Mapped[str] = mapped_column(String(20))
    model: Mapped[str] = mapped_column(String(200))
    dimensions: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(default=now)


class Embedding(Base):
    """One vector for each different text in a workspace, so equal passages are computed once."""

    __tablename__ = "embeddings"

    space_id: Mapped[int] = mapped_column(_cascade("embedding_spaces.id"), primary_key=True)
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, _cascade("workspaces.id"), primary_key=True
    )
    digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    vector: Mapped[np.ndarray] = mapped_column(Vector())


class Entity(Identified, Base):
    __tablename__ = "entities"

    workspace_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("workspaces.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(20))


class EntityName(Base):
    """Every form that leads to an entity. Joining two entities moves their names."""

    __tablename__ = "entity_names"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, _cascade("workspaces.id"), primary_key=True
    )
    key: Mapped[str] = mapped_column(String(200), primary_key=True)
    entity_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("entities.id"), index=True)


class Reading(Base):
    """A passage that a model reads for the graph. It has its own place in the text, so splitting
    the document in another way does not touch it."""

    __tablename__ = "readings"
    __table_args__ = (
        UniqueConstraint("version_id", "start"),
        Index("ix_readings_digest", "workspace_id", "digest"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    workspace_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("workspaces.id"))
    version_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("versions.id"))
    start: Mapped[int]
    end: Mapped[int]
    page: Mapped[int | None]
    context: Mapped[str] = mapped_column(Text, default="")
    digest: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(10), default="waiting", index=True)  # done, failed
    error: Mapped[str] = mapped_column(Text, default="")
    # What was checked and kept, with places inside the passage. A later version of the document
    # with the same passage uses it again.
    result: Mapped[dict[str, Any]] = mapped_column(default=dict)
    model: Mapped[str] = mapped_column(String(200), default="")
    input_tokens: Mapped[int] = mapped_column(default=0)
    output_tokens: Mapped[int] = mapped_column(default=0)
    duration_ms: Mapped[int | None]
    finished_at: Mapped[datetime | None]
    version: Mapped[Version] = relationship()


class Mention(Base):
    __tablename__ = "mentions"
    __table_args__ = (UniqueConstraint("reading_id", "entity_id"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    reading_id: Mapped[int] = mapped_column(_cascade("readings.id"))
    entity_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("entities.id"), index=True)
    start: Mapped[int]  # in the text of the version
    end: Mapped[int]


class Relation(Identified, Base):
    """Stated by a document. What Archive only suspects is computed when asked, never stored."""

    __tablename__ = "relations"
    __table_args__ = (UniqueConstraint("source_id", "target_id", "kind"),)

    workspace_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("workspaces.id"), index=True)
    source_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("entities.id"))
    target_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("entities.id"), index=True)
    kind: Mapped[str] = mapped_column(String(20))


class Evidence(Base):
    """The sentence that shows a relation."""

    __tablename__ = "evidence"
    __table_args__ = (UniqueConstraint("relation_id", "reading_id"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    relation_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("relations.id"))
    reading_id: Mapped[int] = mapped_column(_cascade("readings.id"), index=True)
    start: Mapped[int]
    end: Mapped[int]


class Comparison(Identified, Base):
    """Two passages about the same thing, from different documents, that a model compared."""

    __tablename__ = "comparisons"
    __table_args__ = (UniqueConstraint("workspace_id", "pair"),)

    workspace_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("workspaces.id"))
    pair: Mapped[str] = mapped_column(String(64))  # of both texts, so nothing is compared twice
    first_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("versions.id"), index=True)
    second_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("versions.id"), index=True)
    # start, end and page of the passage. Later also of the words that disagree.
    first: Mapped[dict[str, Any]]
    second: Mapped[dict[str, Any]]
    similarity: Mapped[float]
    status: Mapped[str] = mapped_column(String(10), default="waiting", index=True)  # done, failed
    error: Mapped[str] = mapped_column(Text, default="")
    contradiction: Mapped[bool] = mapped_column(default=False)
    explanation: Mapped[str] = mapped_column(Text, default="")
    dismissed: Mapped[bool] = mapped_column(default=False)
    model: Mapped[str] = mapped_column(String(200), default="")
    input_tokens: Mapped[int] = mapped_column(default=0)
    output_tokens: Mapped[int] = mapped_column(default=0)


class Dataset(Identified, Base):
    """Questions whose right answers are known, to measure searches and answers."""

    __tablename__ = "datasets"

    workspace_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("workspaces.id"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(String(500), default="")
    cases: Mapped[list[Case]] = relationship(order_by="Case.position", viewonly=True)


class Case(Identified, Base):
    __tablename__ = "cases"

    dataset_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("datasets.id"), index=True)
    position: Mapped[int]
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text, default="")
    # [{document_id, quote}]. Empty when the documents do not have the answer.
    evidence: Mapped[list[Any]] = mapped_column(default=list)


class Evaluation(Identified, Base):
    """One run of a dataset with one configuration, and everything needed to understand it."""

    __tablename__ = "evaluations"

    dataset_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("datasets.id"), index=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, _keep("users.id"))
    # A hidden copy of the workspace, without members. It is deleted when the run ends.
    copy_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, _keep("workspaces.id"))
    name: Mapped[str] = mapped_column(String(100), default="")
    status: Mapped[str] = mapped_column(String(10), default="waiting", index=True)
    error: Mapped[str] = mapped_column(Text, default="")
    settings: Mapped[dict[str, Any]]
    models: Mapped[dict[str, Any]] = mapped_column(default=dict)
    corpus: Mapped[dict[str, Any]] = mapped_column(default=dict)
    metrics: Mapped[dict[str, Any]] = mapped_column(default=dict)
    results: Mapped[list[Any]] = mapped_column(default=list)
    progress: Mapped[int] = mapped_column(default=0)
    total: Mapped[int] = mapped_column(default=0)
    started_at: Mapped[datetime | None]
    finished_at: Mapped[datetime | None]
    dataset: Mapped[Dataset] = relationship()


class Search(Identified, Base):
    """What was asked and how the answer was found, to explain and to measure searches."""

    __tablename__ = "searches"

    workspace_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("workspaces.id"), index=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, _keep("users.id"))
    query: Mapped[str] = mapped_column(Text)
    mode: Mapped[str] = mapped_column(String(10))
    filters: Mapped[dict[str, Any]] = mapped_column(default=dict)
    results: Mapped[int]
    trace: Mapped[dict[str, Any]] = mapped_column(default=dict)


class Conversation(Identified, Base):
    """Only the person who started it can see it."""

    __tablename__ = "conversations"
    __table_args__ = (Index("ix_conversations_owner", "workspace_id", "user_id", "updated_at"),)

    workspace_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("workspaces.id"))
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    filters: Mapped[dict[str, Any]] = mapped_column(default=dict)  # what it may read
    updated_at: Mapped[datetime] = mapped_column(default=now)


class Answer(Identified, Base):
    """A question and what was answered. Asking again keeps the earlier answer, hidden."""

    __tablename__ = "answers"

    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, _cascade("conversations.id"), index=True
    )
    kind: Mapped[str] = mapped_column(String(10), default="question")  # or summary
    question: Mapped[str] = mapped_column(Text)
    searched: Mapped[str] = mapped_column(Text, default="")  # the question with its context
    # working, answered, insufficient, unverified, stopped or failed
    status: Mapped[str] = mapped_column(String(12), default="working", index=True)
    statements: Mapped[list[Any]] = mapped_column(default=list)
    error: Mapped[str] = mapped_column(Text, default="")
    replaced: Mapped[bool] = mapped_column(default=False)
    search_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, _keep("searches.id"))
    passages_read: Mapped[int] = mapped_column(default=0)
    passages_total: Mapped[int | None]  # for a summary, how many the document has
    model: Mapped[str] = mapped_column(String(200), default="")
    input_tokens: Mapped[int] = mapped_column(default=0)
    output_tokens: Mapped[int] = mapped_column(default=0)
    cost_usd: Mapped[float | None]
    timings: Mapped[dict[str, Any]] = mapped_column(default=dict)
    feedback: Mapped[int | None]  # 1 or -1
    feedback_note: Mapped[str] = mapped_column(String(1000), default="")
    finished_at: Mapped[datetime | None]
    conversation: Mapped[Conversation] = relationship()
    citations: Mapped[list[AnswerCitation]] = relationship(
        order_by="AnswerCitation.number", cascade="all, delete-orphan", passive_deletes=True
    )


class AnswerCitation(Identified, Base):
    """A quotation that was found in its document. It stays with the version it came from."""

    __tablename__ = "citations"

    answer_id: Mapped[uuid.UUID] = mapped_column(Uuid, _cascade("answers.id"), index=True)
    number: Mapped[int]
    document_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, _keep("documents.id"), index=True)
    version_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, _keep("versions.id"))
    title: Mapped[str] = mapped_column(String(300))
    kind: Mapped[str] = mapped_column(String(10))
    quote: Mapped[str] = mapped_column(Text)  # exactly versions.text[start:end]
    start: Mapped[int]
    end: Mapped[int]
    page: Mapped[int | None]
    location: Mapped[str] = mapped_column(String(200))
    section: Mapped[list[Any]]
    document: Mapped[Document | None] = relationship()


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
