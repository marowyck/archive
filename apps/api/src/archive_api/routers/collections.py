from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..deps import Access, Db, Editor, Viewer
from ..models import Collection, CollectionDocument, Document
from ..schemas import CollectionCreate, CollectionUpdate, DocumentIds
from ..services.collections import tree_ids

router = APIRouter(prefix="/workspaces/{workspace_id}/collections", tags=["collections"])


def _collection(db: Session, access: Access, collection_id: uuid.UUID) -> Collection:
    collection = db.get(Collection, collection_id)
    if collection is None or collection.workspace_id != access.id:
        raise HTTPException(404, "Collection not found.")
    return collection


def _out(collection: Collection, documents: int = 0) -> dict[str, Any]:
    names = ("id", "parent_id", "name", "description", "created_at")
    return {name: getattr(collection, name) for name in names} | {"documents": documents}


@router.get("")
def list_collections(access: Viewer, db: Db) -> list[dict[str, Any]]:
    """A flat list. The tree is in parent_id."""
    query = (
        select(Collection, func.count(CollectionDocument.document_id))
        .outerjoin(CollectionDocument)
        .where(Collection.workspace_id == access.id)
        .group_by(Collection.id)
        .order_by(func.lower(Collection.name))
    )
    return [_out(collection, count) for collection, count in db.execute(query)]


@router.post("", status_code=201)
def create_collection(body: CollectionCreate, access: Editor, db: Db) -> dict[str, Any]:
    if body.parent_id:
        _collection(db, access, body.parent_id)
    collection = Collection(workspace_id=access.id, **body.model_dump())
    db.add(collection)
    db.commit()
    return _out(collection)


@router.patch("/{collection_id}")
def update_collection(
    collection_id: uuid.UUID, body: CollectionUpdate, access: Editor, db: Db
) -> dict[str, Any]:
    collection = _collection(db, access, collection_id)
    changes = body.model_dump(exclude_unset=True)
    if parent := changes.get("parent_id"):
        _collection(db, access, parent)
        if parent in tree_ids(db, access.id, [collection.id]):
            raise HTTPException(409, "A collection cannot go inside itself.")
    for name, value in changes.items():
        if value is not None or name == "parent_id":
            setattr(collection, name, value)
    db.commit()
    return _out(collection)


@router.delete("/{collection_id}", status_code=204)
def delete_collection(collection_id: uuid.UUID, access: Editor, db: Db) -> None:
    """Removes the collections inside it too. Documents stay in the library."""
    db.delete(_collection(db, access, collection_id))
    db.commit()


@router.post("/{collection_id}/documents", status_code=204)
def add_documents(collection_id: uuid.UUID, body: DocumentIds, access: Editor, db: Db) -> None:
    collection = _collection(db, access, collection_id)
    mine = select(Document.id).where(Document.workspace_id == access.id, Document.id.in_(body.ids))
    rows = [{"collection_id": collection.id, "document_id": id_} for id_ in db.scalars(mine)]
    if rows:
        db.execute(insert(CollectionDocument).values(rows).on_conflict_do_nothing())
    db.commit()


@router.post("/{collection_id}/documents/remove", status_code=204)
def remove_documents(collection_id: uuid.UUID, body: DocumentIds, access: Editor, db: Db) -> None:
    collection = _collection(db, access, collection_id)
    db.execute(
        delete(CollectionDocument).where(
            CollectionDocument.collection_id == collection.id,
            CollectionDocument.document_id.in_(body.ids),
        )
    )
    db.commit()
