from __future__ import annotations

from sqlalchemy.orm import Session

from .. import storage
from ..models import Workspace


def delete_workspace(db: Session, workspace: Workspace) -> None:
    """Rows go first: a leftover file is harmless, a row without its file is not."""
    prefix = f"{workspace.id}/"
    db.delete(workspace)
    db.commit()
    storage.delete_prefix(prefix)
