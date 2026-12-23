from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, HTTPException
from sqlalchemy import func, select

from ..deps import Db, Editor, Viewer, limit_by_user
from ..language_models import get_model
from ..models import Comparison, Document, Version
from ..services import comparing, discovery

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["discovery"])


@router.get("/topics", dependencies=[limit_by_user("topics", 60, 60)])
def topics(access: Viewer, db: Db) -> dict[str, Any]:
    return discovery.topics(db, access.workspace)


@router.get("/recurring")
def recurring(access: Viewer, db: Db) -> list[dict[str, Any]]:
    return discovery.recurring(db, access.workspace)


@router.get("/contradictions")
def contradictions(access: Viewer, db: Db) -> dict[str, Any]:
    return discovery.contradictions(db, access.workspace)


@router.post(
    "/contradictions", status_code=202, dependencies=[limit_by_user("contradictions", 20, 3600)]
)
def look_for_contradictions(access: Editor, db: Db) -> dict[str, int]:
    if get_model() is None:
        raise HTTPException(409, "No language model is set up, so Archive cannot compare passages.")
    waiting = select(func.count()).where(
        Comparison.workspace_id == access.id, Comparison.status == "waiting"
    )
    if db.scalar(waiting):
        raise HTTPException(409, "Archive is already comparing passages.")
    return {"pairs": discovery.start_comparing(db, access.workspace)}


@router.post("/contradictions/{comparison_id}/dismiss", status_code=204)
def dismiss(comparison_id: uuid.UUID, access: Editor, db: Db) -> None:
    found = db.get(Comparison, comparison_id)
    if found is None or found.workspace_id != access.id:
        raise HTTPException(404, "Contradiction not found.")
    found.dismissed = True
    db.commit()


@router.get("/documents/{document_id}/related", dependencies=[limit_by_user("related", 60, 60)])
def related(document_id: uuid.UUID, access: Viewer, db: Db) -> dict[str, Any]:
    document = db.get(Document, document_id)
    if document is None or document.workspace_id != access.id:
        raise HTTPException(404, "Document not found.")
    return discovery.related(db, access.workspace, document)


@router.get("/versions/{version_id}/compare/{other_id}")
def compare(version_id: uuid.UUID, other_id: uuid.UUID, access: Viewer, db: Db) -> dict[str, Any]:
    """From the first version to the second."""
    before, after = db.get(Version, version_id), db.get(Version, other_id)
    if before is None or after is None or before.document_id != after.document_id:
        raise HTTPException(404, "Version not found.")
    if before.document.workspace_id != access.id:
        raise HTTPException(404, "Version not found.")
    if "completed" not in (before.status, after.status) or before.status != after.status:
        raise HTTPException(409, "Both versions must be processed before they can be compared.")
    return comparing.compare_versions(db, before, after)
