from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import func, select

from ..deps import Db, Owner, Viewer, limit_by_user
from ..models import Chunk, Document, Version
from ..schemas import Chunking, SearchRequest
from ..services import indexing, pipeline
from ..services import search as service

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["search"])


@router.post("/search", dependencies=[limit_by_user("search", 120, 60)])
def search(body: SearchRequest, access: Viewer, db: Db) -> dict[str, Any]:
    found = service.search(db, access.workspace, body.query, body.filters, body.mode, body.limit)
    items = [service.hit_out(hit) for hit in found.hits]
    entry = service.record(
        db, access.workspace, access.user.id, body.query, body.mode, body.filters, found
    )
    return {
        "id": entry.id,
        "items": items,
        "warnings": found.warnings,
        "timings": found.timings,
        "words": entry.trace["words"],
        "candidates": {"semantic": len(found.semantic), "keyword": len(found.keyword)},
    }


@router.get("/index")
def index_status(access: Viewer, db: Db) -> dict[str, Any]:
    return indexing.status(db, access.workspace)


@router.put("/index")
def update_chunking(body: Chunking, access: Owner, db: Db) -> dict[str, Any]:
    """Applies to documents processed from now on. Rebuild applies it to the others."""
    access.workspace.chunking = body.model_dump()
    db.commit()
    return indexing.status(db, access.workspace)


@router.post("/index/rebuild", status_code=202, dependencies=[limit_by_user("rebuild", 10, 3600)])
def rebuild(access: Owner, db: Db) -> dict[str, int]:
    return {"documents": pipeline.rebuild(db, access.id)}


@router.get("/versions/{version_id}/chunks")
def list_chunks(
    version_id: uuid.UUID, access: Viewer, db: Db,
    after: Annotated[int, Query(ge=-1)] = -1, limit: Annotated[int, Query(ge=1, le=500)] = 200,
) -> dict[str, Any]:  # fmt: skip
    version = db.get(Version, version_id)
    if version is None or db.get_one(Document, version.document_id).workspace_id != access.id:
        raise HTTPException(404, "Version not found.")
    mine = Chunk.version_id == version.id
    query = select(Chunk).where(mine, Chunk.position > after).order_by(Chunk.position)
    names = ("id", "position", "kind", "text", "context", "section", "page", "last_page",
             "location", "start", "end", "tokens")  # fmt: skip
    return {
        "total": db.scalar(select(func.count()).where(mine)),
        "chunking": version.chunking,
        "items": [{n: getattr(c, n) for n in names} for c in db.scalars(query.limit(limit))],
    }
