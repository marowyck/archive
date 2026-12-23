from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..deps import Access, Db, Editor, Owner, Viewer, limit_by_user
from ..language_models import get_model
from ..models import Document, Entity, Relation, Version
from ..schemas import (
    EntityKind,
    EntityMerge,
    EntityUpdate,
    GraphBuild,
    GraphSettings,
    RelationKind,
)
from ..services import graph

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["graph"])


def _entity(db: Session, access: Access, entity_id: uuid.UUID) -> Entity:
    found = db.get(Entity, entity_id)
    if found is None or found.workspace_id != access.id:
        raise HTTPException(404, "Entity not found.")
    return found


@router.get("/graph")
def explore(
    access: Viewer, db: Db,
    kind: Annotated[list[EntityKind], Query(default_factory=list)],
    relation: Annotated[list[RelationKind], Query(default_factory=list)],
    document: Annotated[list[uuid.UUID], Query(default_factory=list)],
    collection: Annotated[list[uuid.UUID], Query(default_factory=list)],
    around: uuid.UUID | None = None,
    suspected: bool = False,
    limit: Annotated[int, Query(ge=1, le=1000)] = 300,
) -> dict[str, Any]:  # fmt: skip
    return graph.explore(
        db, access.id, kinds=list(kind), relations=list(relation), documents=document,
        collections=collection, around=around, suspected=suspected, limit=limit,
    )  # fmt: skip


@router.get("/graph/status")
def status(access: Viewer, db: Db) -> dict[str, Any]:
    return graph.status(db, access.workspace)


@router.post("/graph/build", status_code=202, dependencies=[limit_by_user("graph", 30, 3600)])
def build(body: GraphBuild, access: Editor, db: Db) -> dict[str, int]:
    if get_model() is None:
        raise HTTPException(409, "No language model is set up, so Archive cannot read the graph.")
    query = (
        select(Version)
        .join(Document, Document.current_id == Version.id)
        .where(Document.workspace_id == access.id)
        .order_by(Document.created_at)
    )
    if body.documents:
        query = query.where(Document.id.in_(body.documents))
    return {"passages": sum(graph.start(db, version) for version in db.scalars(query).all())}


@router.post("/graph/stop", status_code=204)
def stop(access: Editor, db: Db) -> None:
    graph.stop(db, access.id)


@router.put("/graph/settings", status_code=204)
def update_settings(body: GraphSettings, access: Owner, db: Db) -> None:
    access.workspace.graph_automatic = body.automatic
    db.commit()


@router.get("/entities")
def find(
    access: Viewer, db: Db, q: Annotated[str, Query(min_length=1, max_length=100)]
) -> list[dict[str, Any]]:
    return graph.find(db, access.id, q)


@router.get("/entities/{entity_id}")
def get_entity(entity_id: uuid.UUID, access: Viewer, db: Db) -> dict[str, Any]:
    return graph.entity_out(db, _entity(db, access, entity_id))


@router.get("/entities/{entity_id}/together/{other_id}")
def together(
    entity_id: uuid.UUID, other_id: uuid.UUID, access: Viewer, db: Db
) -> list[dict[str, Any]]:
    return graph.together(db, _entity(db, access, entity_id), _entity(db, access, other_id))


@router.patch("/entities/{entity_id}")
def update_entity(
    entity_id: uuid.UUID, body: EntityUpdate, access: Editor, db: Db
) -> dict[str, Any]:
    entity = _entity(db, access, entity_id)
    entity.name, entity.kind = body.name or entity.name, body.kind or entity.kind
    db.commit()
    return graph.entity_out(db, entity)


@router.post("/entities/{entity_id}/merge")
def merge(entity_id: uuid.UUID, body: EntityMerge, access: Editor, db: Db) -> dict[str, Any]:
    entity, into = _entity(db, access, entity_id), _entity(db, access, body.into)
    if entity.id == into.id:
        raise HTTPException(409, "Choose another entity.")
    graph.merge(db, entity, into)
    return graph.entity_out(db, into)


@router.get("/relations/{relation_id}")
def get_relation(relation_id: uuid.UUID, access: Viewer, db: Db) -> dict[str, Any]:
    found = db.get(Relation, relation_id)
    if found is None or found.workspace_id != access.id:
        raise HTTPException(404, "Relation not found.")
    return graph.relation_out(db, found)
