"""What changed between two versions, and how much of the work was done again."""

from __future__ import annotations

from typing import Any

from archive_engine.compare import Change, compare
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import AnswerCitation, Chunk, Reading, Version
from .indexing import engine_blocks


def compare_versions(db: Session, before: Version, after: Version) -> dict[str, Any]:
    changes = compare(engine_blocks(db, before), engine_blocks(db, after))
    counts = {kind: sum(c.kind == kind for c in changes) for kind in
              ("same", "changed", "added", "removed")}  # fmt: skip
    return {
        "before": _version(before),
        "after": _version(after),
        "counts": counts,
        "changes": _shorten(changes),
        "passages": _passages(db, before, after),
        "readings": _readings(db, after),
        "citations": db.scalar(
            select(func.count(AnswerCitation.answer_id.distinct())).where(
                AnswerCitation.version_id == before.id
            )
        ),
    }


def _version(version: Version) -> dict[str, Any]:
    names = ("id", "number", "created_at", "words", "filename")
    return {name: getattr(version, name) for name in names}


def _shorten(changes: list[Change]) -> list[dict[str, Any]]:
    """Every change, with one unchanged block on each side of it. The others are counted."""
    near = {
        j
        for i, change in enumerate(changes)
        if change.kind != "same"
        for j in (i - 1, i, i + 1)
    }  # fmt: skip
    found: list[dict[str, Any]] = []
    for i, change in enumerate(changes):
        if i in near:
            block = change.after or change.before
            assert block is not None
            found.append(
                {
                    "kind": change.kind,
                    "block": block.kind,
                    "text": block.text,
                    "parts": change.parts,
                    "page": block.page,
                    "start": block.start,
                    "end": block.end,
                }
            )
        elif found and found[-1]["kind"] == "skipped":
            found[-1]["count"] += 1
        else:
            found.append({"kind": "skipped", "count": 1})
    return found


def _passages(db: Session, before: Version, after: Version) -> dict[str, int]:
    old = select(Chunk.digest).where(Chunk.version_id == before.id)
    reused = func.count().filter(Chunk.digest.in_(old))
    total, kept = db.execute(select(func.count(), reused).where(Chunk.version_id == after.id)).one()
    return {"total": total, "unchanged": kept}


def _readings(db: Session, after: Version) -> dict[str, int]:
    """Passages for the graph. Those that were copied did not take any time."""
    copied = func.count().filter(Reading.duration_ms.is_(None), Reading.status == "done")
    total, kept = db.execute(
        select(func.count(), copied).where(Reading.version_id == after.id)
    ).one()
    return {"total": total, "unchanged": kept}
