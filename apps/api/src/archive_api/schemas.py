"""Request bodies and serialisers. Responses are built explicitly, field by field."""

from __future__ import annotations

import uuid
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, EmailStr, Field, StringConstraints, model_validator

from .models import Block, Document, Step, Version, Workspace

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
Password = Annotated[str, StringConstraints(min_length=10, max_length=200)]
Email = Annotated[EmailStr, AfterValidator(str.lower)]
Color = Literal["lavender", "apricot", "mint", "sky"]
Mark = Literal["orbit", "strata", "lattice", "lens", "spiral", "beacon"]
Role = Literal["viewer", "editor", "owner"]


# The same lists as in archive_engine.graph, which a test compares.
EntityKind = Literal[
    "person", "organization", "place", "project", "technology", "concept", "event", "publication",
    "date",
]  # fmt: skip
RelationKind = Literal[
    "developed_by", "belongs_to", "depends_on", "located_in", "cites", "complements",
    "contradicts", "application_of", "evolution_of", "related_to",
]  # fmt: skip


class Register(BaseModel):
    name: Name
    email: Email
    password: Password


class Login(BaseModel):
    email: Email
    password: str = Field(max_length=200)


class ProfileUpdate(BaseModel):
    name: Name


class PasswordChange(BaseModel):
    current: str = Field(max_length=200)
    new: Password


class AccountDelete(BaseModel):
    email: Email


class WorkspaceCreate(BaseModel):
    name: Name
    description: Description = ""
    color: Color = "lavender"
    mark: Mark = "orbit"


class WorkspaceUpdate(BaseModel):
    name: Name | None = None
    description: Description | None = None
    color: Color | None = None
    mark: Mark | None = None


class RoleChange(BaseModel):
    role: Role


class InvitationCreate(BaseModel):
    role: Literal["viewer", "editor"] = "viewer"


def workspace_out(workspace: Workspace, role: str) -> dict[str, Any]:
    names = ("id", "name", "description", "color", "mark", "created_at")
    return {name: getattr(workspace, name) for name in names} | {"role": role}


Tag = Annotated[
    str, StringConstraints(strip_whitespace=True, to_lower=True, min_length=1, max_length=40)
]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
Day = Annotated[str, StringConstraints(pattern=r"^(\d{4}-\d{2}-\d{2})?$")]


class WebPage(BaseModel):
    url: str = Field(min_length=4, max_length=2000)
    collection_id: uuid.UUID | None = None


class NoteCreate(BaseModel):
    title: Title
    content: str = Field(min_length=1, max_length=200_000)
    collection_id: uuid.UUID | None = None


class NoteUpdate(BaseModel):
    title: Title
    content: str = Field(min_length=1, max_length=200_000)


class DocumentUpdate(BaseModel):
    title: Title | None = None
    author: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] | None = None
    category: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] | None = None
    published: Day | None = None
    tags: list[Tag] | None = Field(default=None, max_length=30)


class CollectionCreate(BaseModel):
    name: Name
    description: Description = ""
    parent_id: uuid.UUID | None = None


class CollectionUpdate(BaseModel):
    name: Name | None = None
    description: Description | None = None
    parent_id: uuid.UUID | None = None


class DocumentIds(BaseModel):
    ids: list[uuid.UUID] = Field(min_length=1, max_length=500)


class Chunking(BaseModel):
    strategy: Literal["structural", "recursive", "semantic", "fixed"]
    size: int = Field(ge=64, le=450)  # the local model reads 512, and the title needs a few
    overlap: int = Field(ge=0, le=200)

    @model_validator(mode="after")
    def _fits(self) -> Chunking:
        if self.overlap > self.size // 2:
            raise ValueError("the overlap can be at most half of the size")
        return self


class Filters(BaseModel):
    collections: list[uuid.UUID] = Field(default=[], max_length=50)
    documents: list[uuid.UUID] = Field(default=[], max_length=200)
    kinds: list[str] = Field(default=[], max_length=20)
    tags: list[Tag] = Field(default=[], max_length=30)
    category: str = Field(default="", max_length=60)
    author: str = Field(default="", max_length=300)
    language: str = Field(default="", max_length=5)
    since: Day = ""
    until: Day = ""


class ConversationCreate(BaseModel):
    filters: Filters = Filters()


class ConversationUpdate(BaseModel):
    title: Annotated[
        str | None, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
    ] = None
    filters: Filters | None = None


class EntityUpdate(BaseModel):
    name: Annotated[
        str | None, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
    ] = None
    kind: EntityKind | None = None


class EntityMerge(BaseModel):
    into: uuid.UUID


class GraphBuild(BaseModel):
    documents: list[uuid.UUID] = Field(default=[], max_length=1000)  # none means every document


class GraphSettings(BaseModel):
    automatic: bool


class Evidence(BaseModel):
    """Words of a document that answer a question. A file names the document by title or filename."""

    document_id: uuid.UUID | None = None
    document: str = Field(default="", max_length=300)
    quote: Annotated[str, StringConstraints(strip_whitespace=True, min_length=4, max_length=1000)]


class CaseInput(BaseModel):
    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
    ]
    answer: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ""
    evidence: list[Evidence] = Field(default=[], max_length=10)


class DatasetCreate(BaseModel):
    name: Name
    description: Description = ""
    cases: list[CaseInput] = Field(default=[], max_length=200)


class EvaluationCreate(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] = ""
    chunking: Chunking | None = None  # nothing keeps the passages of the workspace
    mode: Literal["hybrid", "semantic", "keyword"] = "hybrid"
    k: int = Field(default=5, ge=1, le=20)
    rerank: bool = False
    answers: bool = False
    judge: bool = False


class Question(BaseModel):
    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
    ]


class Feedback(BaseModel):
    value: Literal[1, -1] | None
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] = ""


class SearchRequest(BaseModel):
    query: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
    mode: Literal["hybrid", "semantic", "keyword"] = "hybrid"
    filters: Filters = Filters()
    limit: int = Field(default=20, ge=1, le=50)


def step_out(step: Step) -> dict[str, Any]:
    names = ("name", "status", "attempts", "started_at", "duration_ms", "error", "detail")
    return {name: getattr(step, name) for name in names}


def version_out(version: Version, steps: bool = False) -> dict[str, Any]:
    names = (
        "id", "document_id", "number", "status", "error", "digest", "size", "filename", "kind",
        "media_type", "pages", "words", "language", "details", "warnings", "engine",
        "created_at", "updated_at", "finished_at",
    )  # fmt: skip
    values = {name: getattr(version, name) for name in names}
    return values | ({"steps": [step_out(step) for step in version.steps]} if steps else {})


def document_out(document: Document, latest: Version | None = None) -> dict[str, Any]:
    names = (
        "id", "source", "kind", "title", "author", "category", "tags", "published", "url",
        "created_at", "updated_at", "current_id",
    )  # fmt: skip
    return {name: getattr(document, name) for name in names} | {
        "latest": version_out(latest) if latest else None
    }


def block_out(block: Block) -> dict[str, Any]:
    names = (
        "id", "position", "kind", "level", "text", "page", "location", "section", "rows", "lines",
        "start", "end",
    )  # fmt: skip
    return {name: getattr(block, name) for name in names}
