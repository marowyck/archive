"""The steps that make a version searchable: passages, vectors and a final check."""

from __future__ import annotations

import hashlib
import math
import uuid
from typing import Any

from archive_engine.blocks import Block as EngineBlock
from archive_engine.blocks import Line
from archive_engine.chunk import Options, chunk
from archive_engine.normalize import fold
from sqlalchemy import cast, delete, exists, func, insert, literal, select, text
from sqlalchemy.dialects.postgresql import REGCONFIG
from sqlalchemy.dialects.postgresql import insert as upsert
from sqlalchemy.orm import Session

from ..embeddings import configured
from ..models import Block, Chunk, Document, Embedding, EmbeddingSpace, Step, Version, Workspace
from ..settings import get_settings

BATCH = 32
CONFIGS = {
    "da": "danish", "de": "german", "en": "english", "es": "spanish", "fi": "finnish",
    "fr": "french", "hu": "hungarian", "it": "italian", "nl": "dutch", "no": "norwegian",
    "pt": "portuguese", "ro": "romanian", "ru": "russian", "sv": "swedish", "tr": "turkish",
}  # fmt: skip


def text_config(language: str) -> str:
    return CONFIGS.get(language, "simple")


def configured_space(db: Session) -> EmbeddingSpace:
    """The space of the model in the settings, created with its own index the first time."""
    embedder, provider = configured(), get_settings().embedding_provider
    query = select(EmbeddingSpace).where(
        EmbeddingSpace.provider == provider,
        EmbeddingSpace.model == embedder.model,
        EmbeddingSpace.dimensions == embedder.dimensions,
    )
    space = db.scalar(query)
    if space is None:
        db.execute(select(func.pg_advisory_xact_lock(0x41524348)))
        space = db.scalar(query)
    if space is None:
        space = EmbeddingSpace(
            provider=provider, model=embedder.model, dimensions=embedder.dimensions
        )
        db.add(space)
        db.flush()
        # Both numbers come from our own table and settings.
        db.execute(
            text(
                f"create index if not exists ix_embeddings_space_{space.id} on embeddings "
                f"using hnsw ((vector::vector({space.dimensions})) vector_cosine_ops) "
                f"where space_id = {space.id}"
            )
        )
    return space


def engine_blocks(db: Session, version: Version) -> list[EngineBlock]:
    query = select(Block).where(Block.version_id == version.id).order_by(Block.position)
    return [
        EngineBlock(
            kind=b.kind, text=b.text, level=b.level, page=b.page, location=b.location,
            section=b.section, start=b.start, end=b.end,
            lines=[Line(x["start"], x["end"], x["page"], x["box"]) for x in b.lines],
        )
        for b in db.scalars(query)
    ]  # fmt: skip


def embedding_input(title: str, section: list[str], context: str, content: str) -> str:
    """A passage with where it comes from, because alone it may not say what it is about."""
    trail = [part[:80] for part in [title, *section[-2:]] if part]
    return "\n".join(part for part in (" > ".join(dict.fromkeys(trail)), context, content) if part)


def _title(version: Version) -> str:
    found = "" if version.document.title_edited else version.details.get("title", "")
    return found or version.document.title


def chunk_version(db: Session, version: Version) -> dict[str, Any]:
    document = version.document
    workspace = db.get_one(Workspace, document.workspace_id)
    embedder = configured()
    options = Options(**workspace.chunking)
    chunks = chunk(
        version.text, engine_blocks(db, version), options,
        starts=embedder.token_starts(version.text), embed=embedder.passages,
    )  # fmt: skip
    title, config = _title(version), text_config(version.language)

    def vector(value: str, weight: str) -> Any:
        return func.setweight(
            func.to_tsvector(cast(literal(config), REGCONFIG), value), text(f"'{weight}'")
        )

    db.execute(delete(Chunk).where(Chunk.version_id == version.id))
    for position, item in enumerate(chunks):
        source = embedding_input(title, item.section, item.context, item.text)
        db.execute(
            insert(Chunk).values(
                workspace_id=document.workspace_id,
                version_id=version.id,
                position=position,
                kind=item.kind,
                text=item.text,
                context=item.context,
                section=item.section,
                page=item.page,
                last_page=item.last_page,
                location=item.location,
                start=item.start,
                end=item.end,
                tokens=item.tokens,
                config=config,
                digest=hashlib.sha256(source.encode()).hexdigest(),
                search=vector(fold(" ".join(item.section)), "B").op("||")(
                    vector(fold(f"{item.context}\n{item.text}"), "C")
                ),
            )
        )
    version.chunking = dict(workspace.chunking)
    return {"passages": len(chunks), "strategy": options.strategy, "size": options.size}


def _missing(space: EmbeddingSpace, chunks: Any) -> Any:
    known = exists().where(
        Embedding.space_id == space.id,
        Embedding.workspace_id == Chunk.workspace_id,
        Embedding.digest == Chunk.digest,
    )
    return chunks.where(~known)


def embed_version(db: Session, version: Version) -> dict[str, Any]:
    """Saves after each batch, so a long document continues where it stopped."""
    space, embedder = configured_space(db), configured()
    workspace_id, title = version.document.workspace_id, _title(version)
    query = _missing(space, select(Chunk).where(Chunk.version_id == version.id))
    items = list({c.digest: c for c in db.scalars(query)}.values())
    # Only the hash of what a vector is made from is stored, so build it again.
    sources = [embedding_input(title, c.section, c.context, c.text) for c in items]
    digests = [c.digest for c in items]
    for i in range(0, len(items), BATCH):
        vectors = embedder.passages(sources[i : i + BATCH])
        rows = [
            {
                "space_id": space.id,
                "workspace_id": workspace_id,
                "digest": digest,
                "vector": vector,
            }
            for digest, vector in zip(digests[i : i + BATCH], vectors, strict=True)
        ]
        db.execute(upsert(Embedding).values(rows).on_conflict_do_nothing())
        db.commit()
    total = db.scalar(select(func.count()).where(Chunk.version_id == version.id)) or 0
    return {"model": space.model, "vectors": len(items), "reused": total - len(items)}


def check_version(db: Session, version: Version) -> dict[str, Any]:
    """Every passage has a vector. Then the workspace moves to this model if it is ready."""
    space = configured_space(db)
    workspace_id = version.document.workspace_id
    missing = _missing(space, select(func.count(Chunk.id)).where(Chunk.version_id == version.id))
    if db.scalar(missing):
        raise RuntimeError("passages without vectors")
    workspace = db.get_one(Workspace, workspace_id, with_for_update=True)
    if workspace.space_id != space.id:
        behind = _missing(
            space,
            select(func.count(Chunk.id))
            .join(Document, Document.current_id == Chunk.version_id)
            .where(Chunk.workspace_id == workspace_id),
        )
        if not db.scalar(behind):
            workspace.space_id = space.id
    total = db.scalar(select(func.count()).where(Chunk.version_id == version.id)) or 0
    return {"passages": total, "space": space.id}


def forget_unused_vectors(db: Session, workspace_id: uuid.UUID | None = None) -> None:
    """Vectors whose text is gone, or whose model is no longer used."""
    used = exists().where(
        Chunk.workspace_id == Embedding.workspace_id, Chunk.digest == Embedding.digest
    )
    query = delete(Embedding).where(~used)
    if workspace_id:
        query = query.where(Embedding.workspace_id == workspace_id)
    db.execute(query.execution_options(synchronize_session=False))
    if workspace_id is None:
        left = exists().where(
            Workspace.id == Embedding.workspace_id,
            Workspace.space_id != Embedding.space_id,
            Embedding.space_id != configured_space(db).id,
        )
        db.execute(delete(Embedding).where(left).execution_options(synchronize_session=False))
    db.commit()


def never_indexed(db: Session) -> list[Version]:
    """Read by an earlier release, which had no search."""
    indexed = exists().where(Step.version_id == Version.id, Step.name == "index")
    return list(db.scalars(select(Version).where(Version.status == "completed", ~indexed)))


def outdated_versions(db: Session) -> list[Version]:
    """Current versions of workspaces that still use the vectors of an earlier model."""
    space = configured_space(db)
    query = (
        select(Version)
        .join(Document, Document.current_id == Version.id)
        .join(Workspace, Workspace.id == Document.workspace_id)
        .where(Workspace.space_id != space.id, Version.status == "completed")
    )
    return list(db.scalars(query))


def status(db: Session, workspace: Workspace) -> dict[str, Any]:
    """What the index of a workspace holds now."""
    current = (
        select(
            func.count(Chunk.id),
            func.count(Chunk.version_id.distinct()),
            func.coalesce(func.avg(Chunk.tokens), 0),
        )
        .join(Document, Document.current_id == Chunk.version_id)
        .where(Chunk.workspace_id == workspace.id)
    )
    passages, documents, tokens = db.execute(current).one()
    different = db.scalar(
        select(func.count())
        .select_from(Version)
        .join(Document, Document.current_id == Version.id)
        .where(Document.workspace_id == workspace.id, Version.chunking != workspace.chunking)
    )
    space = db.get(EmbeddingSpace, workspace.space_id) if workspace.space_id else None
    return {
        "chunking": workspace.chunking,
        "passages": passages,
        "documents": documents,
        "average_tokens": math.floor(tokens),
        "outdated_documents": different,
        "model": space
        and {"provider": space.provider, "name": space.model, "dimensions": space.dimensions},
    }
