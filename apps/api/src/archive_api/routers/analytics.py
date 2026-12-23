from __future__ import annotations

import uuid
from typing import Any, Literal

from fastapi import APIRouter, HTTPException

from ..deps import Db, Viewer, limit_by_user
from ..models import Search
from ..services import analytics as service

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["analytics"])


@router.get("/analytics", dependencies=[limit_by_user("analytics", 60, 60)])
def analytics(access: Viewer, db: Db, days: Literal["7", "30", "90"] = "30") -> dict[str, Any]:
    return service.overview(db, access.workspace, int(days))


@router.get("/searches")
def recent_searches(access: Viewer, db: Db, problems: bool = False) -> list[dict[str, Any]]:
    """Only your own: what other people ask is theirs."""
    return service.recent(db, access.id, access.user.id, problems)


@router.get("/searches/{search_id}")
def explain_search(search_id: uuid.UUID, access: Viewer, db: Db) -> dict[str, Any]:
    found = db.get(Search, search_id)
    if found is None or found.workspace_id != access.id or found.user_id != access.user.id:
        raise HTTPException(404, "Search not found.")
    return service.explain(db, found)
