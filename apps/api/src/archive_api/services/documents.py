"""Creating documents and versions, and removing them with their files."""

from __future__ import annotations

import hashlib
import tempfile
import uuid
from pathlib import Path, PurePosixPath
from typing import IO

from archive_engine.sniff import identify
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from .. import storage
from ..models import AnswerCitation, Document, Version, now
from . import graph
from .indexing import forget_unused_vectors

TERMINAL = ("completed", "failed")


class Duplicate(Exception):
    def __init__(self, document: Document) -> None:
        super().__init__(f"This file is already in the workspace as “{document.title}”.")
        self.document = document


def find_duplicate(
    db: Session, workspace_id: uuid.UUID, digest: str, ignore: uuid.UUID | None = None
) -> Document | None:
    """A document whose newest version has exactly these bytes."""
    newest = (
        select(func.max(Version.number))
        .where(Version.document_id == Document.id)
        .correlate(Document)
        .scalar_subquery()
    )
    query = (
        select(Document)
        .join(Version, Version.document_id == Document.id)
        .where(
            Document.workspace_id == workspace_id,
            Version.digest == digest,
            Version.number == newest,
            Version.status != "failed",
        )
    )
    if ignore:
        query = query.where(Document.id != ignore)
    return db.scalars(query.limit(1)).first()


def copy_and_hash(source: IO[bytes], target: IO[bytes]) -> tuple[str, int]:
    digest, size = hashlib.sha256(), 0
    while chunk := source.read(1024 * 1024):
        digest.update(chunk)
        size += len(chunk)
        target.write(chunk)
    return digest.hexdigest(), size


def store_file(db: Session, workspace_id: uuid.UUID, version: Version, source: IO[bytes]) -> None:
    """Check, hash and keep the original bytes. Raises Refused or Duplicate."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "original"
        with path.open("wb") as target:
            version.digest, version.size = copy_and_hash(source, target)
        version.kind, version.media_type = identify(path, version.filename)
        # One upload at a time per workspace here, so two equal files cannot both pass.
        db.execute(select(func.pg_advisory_xact_lock(workspace_id.int & (2**63 - 1))))
        duplicate = find_duplicate(db, workspace_id, version.digest, version.document_id)
        if duplicate:
            raise Duplicate(duplicate)
        key = storage.original_key(workspace_id, version.digest)
        if not storage.exists(key):
            with path.open("rb") as content:
                storage.put(key, content, version.media_type)


def add_version(
    db: Session, document: Document, user_id: uuid.UUID | None, filename: str, kind: str = ""
) -> Version:
    latest = db.scalar(select(func.max(Version.number)).where(Version.document_id == document.id))
    version = Version(
        id=uuid.uuid4(), document_id=document.id, created_by=user_id, number=(latest or 0) + 1,
        status="uploaded", filename=safe_name(filename), kind=kind or document.kind,
    )  # fmt: skip
    document.updated_at = now()
    return version


def safe_name(name: str) -> str:
    name = PurePosixPath(name.replace("\\", "/")).name
    return "".join(c for c in name if c.isprintable())[-300:] or "document"


def title_from(name: str) -> str:
    stem = PurePosixPath(name).stem
    return " ".join(stem.replace("_", " ").replace("-", " ").split())[:300] or "Untitled"


def delete_document(db: Session, document: Document) -> None:
    workspace_id = document.workspace_id
    digests = set(
        db.scalars(
            select(Version.digest).where(
                Version.document_id == document.id, Version.digest.is_not(None)
            )
        )
    )
    # Answers keep their sentences, but not words copied from a document that is gone.
    db.execute(
        update(AnswerCitation)
        .where(AnswerCitation.document_id == document.id)
        .values(quote="", section=[])
        .execution_options(synchronize_session=False)
    )
    db.delete(document)
    db.flush()
    graph.forget_unused(db, document.workspace_id)
    still_used = set(
        db.scalars(
            select(Version.digest)
            .join(Document, Version.document_id == Document.id)
            .where(Document.workspace_id == workspace_id, Version.digest.in_(digests))
        )
    )
    db.commit()
    forget_unused_vectors(db, workspace_id)
    for digest in digests - still_used:
        storage.delete(storage.original_key(workspace_id, str(digest)))


def fetch_original(version: Version, workspace_id: uuid.UUID, target: Path) -> None:
    storage.fetch(storage.original_key(workspace_id, str(version.digest)), str(target))
