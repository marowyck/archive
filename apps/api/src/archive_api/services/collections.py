from __future__ import annotations

import uuid
from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Collection


def tree_ids(db: Session, workspace_id: uuid.UUID, roots: Iterable[uuid.UUID]) -> list[uuid.UUID]:
    """These collections and everything below them, never leaving the workspace."""
    tree = (
        select(Collection.id)
        .where(Collection.workspace_id == workspace_id, Collection.id.in_(list(roots)))
        .cte(recursive=True)
    )
    children = select(Collection.id).where(Collection.parent_id == tree.c.id)
    return list(db.scalars(select(tree.union(children).c.id)))
