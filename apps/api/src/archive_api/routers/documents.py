from __future__ import annotations

import hashlib
import io
import uuid
from typing import IO, Annotated, Any, Literal
from urllib.parse import quote

from archive_engine.sniff import Refused
from fastapi import APIRouter, Form, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from .. import fetch, links, storage
from ..deps import Access, Db, Editor, Viewer, limit_by_user
from ..models import Block, Collection, CollectionDocument, Document, Version, now
from ..schemas import (
    DocumentUpdate,
    NoteCreate,
    NoteUpdate,
    WebPage,
    block_out,
    document_out,
    version_out,
)
from ..services import pipeline
from ..services.collections import tree_ids
from ..services.documents import (
    TERMINAL,
    Duplicate,
    add_version,
    delete_document,
    store_file,
    title_from,
)

router = APIRouter(tags=["documents"])
BASE = "/workspaces/{workspace_id}"
SORTS = {
    "updated": Document.updated_at.desc(),
    "title": func.lower(Document.title),
    "published": Document.published.desc(),
}


def _document(db: Session, access: Access, document_id: uuid.UUID) -> Document:
    document = db.get(Document, document_id)
    if document is None or document.workspace_id != access.id:
        raise HTTPException(404, "Document not found.")
    return document


def _version(db: Session, access: Access, version_id: uuid.UUID) -> Version:
    version = db.get(Version, version_id)
    if version is None or version.document.workspace_id != access.id:
        raise HTTPException(404, "Version not found.")
    return version


def _latest(db: Session, documents: list[Document]) -> dict[uuid.UUID, Version]:
    query = (
        select(Version)
        .where(Version.document_id.in_([d.id for d in documents]))
        .ext(distinct_on(Version.document_id))
        .order_by(Version.document_id, Version.number.desc())
    )
    return {version.document_id: version for version in db.scalars(query)}


def _receive(db: Session, document: Document, version: Version, content: IO[bytes]) -> Version:
    """Keep the bytes and leave the rest to a worker."""
    try:
        store_file(db, document.workspace_id, version, content)
    except Refused as error:
        db.rollback()
        raise HTTPException(415, str(error)) from error
    except Duplicate as error:
        found = {"message": str(error), "document_id": str(error.document.id)}
        db.rollback()
        raise HTTPException(409, found) from error
    document.kind = version.kind if document.current_id is None else document.kind
    db.add(version)
    pipeline.enqueue(db, version)
    return version


def _create(
    db: Session, access: Access, source: str, title: str, kind: str, collection_id: uuid.UUID | None,
    url: str | None = None,
) -> Document:  # fmt: skip
    document = Document(
        workspace_id=access.id, created_by=access.user.id, source=source, kind=kind, title=title,
        url=url, title_edited=source == "note",
    )  # fmt: skip
    db.add(document)
    db.flush()
    if collection_id:
        collection = db.get(Collection, collection_id)
        if collection is None or collection.workspace_id != access.id:
            raise HTTPException(404, "Collection not found.")
        db.add(CollectionDocument(collection_id=collection_id, document_id=document.id))
    return document


@router.get(BASE + "/documents")
def list_documents(
    access: Viewer,
    db: Db,
    q: Annotated[str, Query(max_length=200)] = "",
    kind: str = "",
    source: str = "",
    tag: str = "",
    category: str = "",
    collection: uuid.UUID | None = None,
    status: Literal["", "ready", "working", "failed"] = "",
    sort: Literal["updated", "title", "published"] = "updated",
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> dict[str, Any]:
    query = select(Document).where(Document.workspace_id == access.id)
    for word in q.split():
        pattern = "%" + word.replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_") + "%"
        query = query.where(Document.title.ilike(pattern) | Document.author.ilike(pattern))
    if kind:
        query = query.where(Document.kind == kind)
    if source:
        query = query.where(Document.source == source)
    if tag:
        query = query.where(Document.tags.contains([tag]))
    if category:
        query = query.where(Document.category == category)
    if collection:
        members = select(CollectionDocument.document_id).where(
            CollectionDocument.collection_id.in_(tree_ids(db, access.id, [collection]))
        )
        query = query.where(Document.id.in_(members))
    if status:
        newest = (
            select(Version.status)
            .where(Version.document_id == Document.id)
            .order_by(Version.number.desc())
            .limit(1)
            .correlate(Document)
            .scalar_subquery()
        )
        wanted = {
            "ready": newest == "completed",
            "failed": newest == "failed",
            "working": newest.not_in(TERMINAL),
        }
        query = query.where(wanted[status])
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    page = list(db.scalars(query.order_by(SORTS[sort], Document.id).offset(offset).limit(limit)))
    latest = _latest(db, page)
    return {"total": total, "items": [document_out(d, latest.get(d.id)) for d in page]}


@router.get(BASE + "/facets")
def facets(access: Viewer, db: Db) -> dict[str, Any]:
    """The values that exist, for filters."""
    mine = Document.workspace_id == access.id
    tag = func.unnest(Document.tags).label("tag")
    tags = db.execute(
        select(tag, func.count())
        .where(mine)
        .group_by(tag)
        .order_by(func.count().desc(), tag)
        .limit(100)
    )

    def values(column: Any) -> list[dict[str, Any]]:
        rows = db.execute(
            select(column, func.count()).where(mine, column != "").group_by(column).order_by(column)
        )
        return [{"value": value, "count": count} for value, count in rows]

    return {
        "tags": [{"value": value, "count": count} for value, count in tags],
        "kinds": values(Document.kind),
        "categories": values(Document.category),
        "authors": values(Document.author),
    }


@router.post(
    BASE + "/documents/upload", status_code=201, dependencies=[limit_by_user("upload", 600, 3600)]
)
def upload(
    access: Editor,
    db: Db,
    file: UploadFile,
    collection_id: Annotated[uuid.UUID | None, Form()] = None,
) -> dict[str, Any]:
    name = file.filename or "document"
    document = _create(db, access, "upload", title_from(name), "", collection_id)
    version = _receive(db, document, add_version(db, document, access.user.id, name), file.file)
    return document_out(document, version)


@router.post(
    BASE + "/documents/web", status_code=201, dependencies=[limit_by_user("web", 60, 3600)]
)
def add_web_page(body: WebPage, access: Editor, db: Db) -> dict[str, Any]:
    url = body.url if "://" in body.url else f"https://{body.url}"
    try:
        url = fetch.check(url)
    except fetch.FetchError as error:
        raise HTTPException(422, str(error)) from error
    known = select(Document).where(Document.workspace_id == access.id, Document.url == url)
    if existing := db.scalars(known.limit(1)).first():
        found = {
            "message": "This page is already in the workspace.",
            "document_id": str(existing.id),
        }
        raise HTTPException(409, found)
    document = _create(db, access, "web", url[:300], "html", body.collection_id, url)
    version = add_version(db, document, access.user.id, url.rstrip("/").rsplit("/", 1)[-1], "html")
    db.add(version)
    pipeline.enqueue(db, version)
    return document_out(document, version)


@router.post(BASE + "/notes", status_code=201)
def create_note(body: NoteCreate, access: Editor, db: Db) -> dict[str, Any]:
    document = _create(db, access, "note", body.title, "md", body.collection_id)
    version = add_version(db, document, access.user.id, "note.md")
    return document_out(
        document, _receive(db, document, version, io.BytesIO(body.content.encode()))
    )


@router.put(BASE + "/notes/{document_id}")
def update_note(document_id: uuid.UUID, body: NoteUpdate, access: Editor, db: Db) -> dict[str, Any]:
    """Saving different text makes a version. Saving the same text changes nothing."""
    document = _document(db, access, document_id)
    if document.source != "note":
        raise HTTPException(409, "Only notes can be edited here.")
    document.title, document.updated_at = body.title, now()
    latest = _latest(db, [document])[document.id]
    content = body.content.encode()
    key = storage.original_key(access.id, str(latest.digest))
    if storage.read(key) == content:
        db.commit()
        return document_out(document, latest)
    version = add_version(db, document, access.user.id, "note.md")
    return document_out(document, _receive(db, document, version, io.BytesIO(content)))


@router.get(BASE + "/notes/{document_id}")
def read_note(document_id: uuid.UUID, access: Viewer, db: Db) -> dict[str, Any]:
    document = _document(db, access, document_id)
    if document.source != "note":
        raise HTTPException(404, "Note not found.")
    latest = _latest(db, [document])[document.id]
    content = storage.read(storage.original_key(access.id, str(latest.digest))).decode()
    return document_out(document, latest) | {"content": content}


@router.get(BASE + "/documents/{document_id}")
def get_document(document_id: uuid.UUID, access: Viewer, db: Db) -> dict[str, Any]:
    document = _document(db, access, document_id)
    versions = pipeline.document_versions(db, document)
    held = select(Collection.id, Collection.name).join(CollectionDocument).where(
        CollectionDocument.document_id == document.id
    )  # fmt: skip
    return document_out(document, versions[0]) | {
        "versions": [version_out(version, steps=True) for version in versions],
        "collections": [{"id": id_, "name": name} for id_, name in db.execute(held)],
    }


@router.patch(BASE + "/documents/{document_id}")
def update_document(
    document_id: uuid.UUID, body: DocumentUpdate, access: Editor, db: Db
) -> dict[str, Any]:
    document = _document(db, access, document_id)
    changes = body.model_dump(exclude_none=True)
    if "tags" in changes:
        changes["tags"] = list(dict.fromkeys(changes["tags"]))
    if "title" in changes:
        document.title_edited = True
    for name, value in changes.items():
        setattr(document, name, value)
    document.updated_at = now()
    db.commit()
    return document_out(document, _latest(db, [document])[document.id])


@router.delete(BASE + "/documents/{document_id}", status_code=204)
def remove_document(document_id: uuid.UUID, access: Editor, db: Db) -> None:
    delete_document(db, _document(db, access, document_id))


@router.post(BASE + "/documents/{document_id}/upload", status_code=201)
def upload_version(
    document_id: uuid.UUID, access: Editor, db: Db, file: UploadFile
) -> dict[str, Any]:
    document = _document(db, access, document_id)
    if document.source == "note":
        raise HTTPException(409, "Edit the note instead of uploading a file.")
    latest = _latest(db, [document]).get(document.id)
    version = add_version(db, document, access.user.id, file.filename or "document")
    if latest and latest.status not in TERMINAL:
        raise HTTPException(409, "Wait for the last version to finish.")
    if latest and latest.status == "completed":
        digest = hashlib.sha256()
        while chunk := file.file.read(1024 * 1024):
            digest.update(chunk)
        file.file.seek(0)
        if digest.hexdigest() == latest.digest:
            raise HTTPException(409, "This file is the same as the last version.")
    version = _receive(db, document, version, file.file)
    return document_out(document, version)


@router.post(BASE + "/documents/{document_id}/refresh", status_code=201)
def refresh_web_page(document_id: uuid.UUID, access: Editor, db: Db) -> dict[str, Any]:
    document = _document(db, access, document_id)
    latest = _latest(db, [document])[document.id]
    if document.source != "web":
        raise HTTPException(409, "Only web pages can be fetched again.")
    if latest.status not in TERMINAL:
        raise HTTPException(409, "Wait for the last version to finish.")
    version = add_version(db, document, access.user.id, latest.filename, "html")
    db.add(version)
    pipeline.enqueue(db, version)
    return document_out(document, version)


@router.get(BASE + "/versions/{version_id}")
def get_version(version_id: uuid.UUID, access: Viewer, db: Db) -> dict[str, Any]:
    return version_out(_version(db, access, version_id), steps=True)


@router.get(BASE + "/versions/{version_id}/blocks")
def list_blocks(
    version_id: uuid.UUID, access: Viewer, db: Db,
    after: Annotated[int, Query(ge=-1)] = -1, limit: Annotated[int, Query(ge=1, le=1000)] = 400,
) -> dict[str, Any]:  # fmt: skip
    version = _version(db, access, version_id)
    query = select(Block).where(Block.version_id == version.id, Block.position > after)
    blocks = list(db.scalars(query.order_by(Block.position).limit(limit)))
    total = db.scalar(select(func.count()).where(Block.version_id == version.id))
    return {"total": total, "items": [block_out(block) for block in blocks]}


@router.post(BASE + "/versions/{version_id}/link")
def create_link(version_id: uuid.UUID, access: Viewer, db: Db) -> dict[str, str]:
    version = _version(db, access, version_id)
    if not version.digest:
        raise HTTPException(409, "This version has no file yet.")
    return {"url": links.create(version.id)}


@router.post(BASE + "/versions/{version_id}/retry")
def retry(version_id: uuid.UUID, access: Editor, db: Db) -> dict[str, Any]:
    """Continue from the step that failed."""
    version = _version(db, access, version_id)
    if version.status != "failed":
        raise HTTPException(409, "Only a failed version can be tried again.")
    pipeline.restart(db, version, pipeline.first_unfinished(version))
    return version_out(version, steps=True)


@router.post(BASE + "/versions/{version_id}/reprocess")
def reprocess(version_id: uuid.UUID, access: Editor, db: Db) -> dict[str, Any]:
    """Read the original file again, for example after the engine improved."""
    version = _version(db, access, version_id)
    if version.status not in TERMINAL:
        raise HTTPException(409, "This version is still being processed.")
    if not version.digest:
        raise HTTPException(409, "This version has no file yet.")
    pipeline.restart(db, version, "store")
    return version_out(version, steps=True)


@router.get(BASE + "/queue")
def queue(
    access: Viewer, db: Db, status: Literal["", "working", "failed", "completed"] = "",
    offset: Annotated[int, Query(ge=0)] = 0, limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> dict[str, Any]:  # fmt: skip
    mine = (
        select(Version)
        .join(Document, Version.document_id == Document.id)
        .where(Document.workspace_id == access.id)
    )
    group = func.count().filter
    counts = db.execute(
        select(
            group(Version.status.not_in(TERMINAL)),
            group(Version.status == "failed"),
            group(Version.status == "completed"),
        )
        .join(Document, Version.document_id == Document.id)
        .where(Document.workspace_id == access.id)
    ).one()
    query = mine
    if status == "working":
        query = query.where(Version.status.not_in(TERMINAL))
    elif status:
        query = query.where(Version.status == status)
    rows = db.scalars(
        query.order_by(Version.updated_at.desc(), Version.id).offset(offset).limit(limit)
    )
    return {
        "counts": dict(zip(("working", "failed", "completed"), counts, strict=True)),
        "items": [version_out(v, steps=True) | {"title": v.document.title} for v in rows],
    }


INLINE = ("pdf", "image")


@router.get("/files/{token}", include_in_schema=False)
def download(token: str, db: Db) -> StreamingResponse:
    """The signature is the permission. Only PDF and images may open in the browser."""
    try:
        version_id = links.verify(token)
    except ValueError:
        version_id = None
    version = db.get(Version, version_id) if version_id else None
    if version is None or not version.digest:
        raise HTTPException(404, "This link has expired. Go back and open the file again.")
    size, chunks = storage.stream(
        storage.original_key(version.document.workspace_id, version.digest)
    )
    mode = "inline" if version.kind in INLINE else "attachment"
    media_type = version.media_type if version.kind in INLINE else "application/octet-stream"
    return StreamingResponse(
        chunks,
        media_type=media_type,
        headers={
            "content-length": str(size),
            "content-disposition": f"{mode}; filename*=UTF-8''{quote(version.filename)}",
            "content-security-policy": "sandbox; default-src 'none'",
        },
    )
