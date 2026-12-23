"""How a workspace is used, how long each stage takes and what goes wrong.

Counts and times cover everybody. The words of a question are only shown to who asked it.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import Date, Float, cast, func, select, true
from sqlalchemy.orm import Session, aliased

from ..models import (
    Answer,
    Chunk,
    Conversation,
    Document,
    Embedding,
    Entity,
    Reading,
    Search,
    Step,
    Version,
    Workspace,
)


def _spread(value: Any) -> tuple[Any, Any]:
    """The usual time, and the time that 19 of 20 stay under."""
    number = cast(value, Float)
    return (
        func.percentile_cont(0.5).within_group(number),
        func.percentile_cont(0.95).within_group(number),
    )


def _whole(value: float | None) -> int | None:
    return None if value is None else round(value)


def overview(db: Session, workspace: Workspace, days: int) -> dict[str, Any]:
    today = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    since = today - timedelta(days=days - 1)
    return {
        "days": days,
        "contents": _contents(db, workspace.id),
        "daily": _daily(db, workspace.id, since, days),
        "processing": _processing(db, workspace.id, since),
        "searches": _searches(db, workspace.id, since),
        "answers": _answers(db, workspace.id, since),
        "failures": _failures(db, workspace.id),
        "graph": _graph(db, workspace.id, since),
    }


def _contents(db: Session, workspace_id: uuid.UUID) -> dict[str, Any]:
    def count(model: Any) -> int:
        return db.scalar(select(func.count()).where(model.workspace_id == workspace_id)) or 0

    # The same file in two versions is stored once.
    files = (
        select(Version.digest, func.max(Version.size).label("size"))
        .join(Document, Document.id == Version.document_id)
        .where(Document.workspace_id == workspace_id, Version.digest.is_not(None))
        .group_by(Version.digest)
        .subquery()
    )
    versions = select(func.count(Version.id)).join(Document, Document.id == Version.document_id)
    return {
        "documents": count(Document),
        "versions": db.scalar(versions.where(Document.workspace_id == workspace_id)) or 0,
        "passages": count(Chunk),
        "vectors": count(Embedding),
        "entities": count(Entity),
        "bytes": int(db.scalar(select(func.coalesce(func.sum(files.c.size), 0))) or 0),
    }


def _daily(db: Session, workspace_id: uuid.UUID, since: datetime, days: int) -> list[Any]:
    def per_day(column: Any, *where: Any) -> dict[Any, int]:
        day = cast(func.timezone("UTC", column), Date)
        rows = db.execute(select(day, func.count()).where(column >= since, *where).group_by(day))
        return dict(rows.tuples().all())

    mine = select(Conversation.id).where(Conversation.workspace_id == workspace_id)
    documents = per_day(Document.created_at, Document.workspace_id == workspace_id)
    searches = per_day(
        Search.created_at, Search.workspace_id == workspace_id, Search.mode != "answer"
    )
    answers = per_day(Answer.created_at, Answer.conversation_id.in_(mine))
    dates = [(since + timedelta(days=i)).date() for i in range(days)]
    return [
        {
            "day": day.isoformat(),
            "documents": documents.get(day, 0),
            "searches": searches.get(day, 0),
            "answers": answers.get(day, 0),
        }
        for day in dates
    ]


def _processing(db: Session, workspace_id: uuid.UUID, since: datetime) -> list[Any]:
    usual, slow = _spread(Step.duration_ms)
    rows = db.execute(
        select(
            Step.name,
            func.count().filter(Step.status == "done"),
            func.count().filter(Step.status == "failed"),
            usual.filter(Step.status == "done"),
            slow.filter(Step.status == "done"),
        )
        .join(Version, Version.id == Step.version_id)
        .join(Document, Document.id == Version.document_id)
        .where(
            Document.workspace_id == workspace_id,
            Step.started_at >= since,
            Step.status.in_(("done", "failed")),
        )
        .group_by(Step.name)
        .order_by(func.min(Step.position))
    )
    return [
        {"name": n, "done": d, "failed": f, "usual_ms": _whole(u), "slow_ms": _whole(s)}
        for n, d, f, u, s in rows
    ]


def _stages(db: Session, table: Any, column: Any, where: Any) -> list[dict[str, Any]]:
    """Times that are kept as one object for each run."""
    each = func.jsonb_each_text(column).table_valued("key", "value")
    usual, slow = _spread(each.c.value)
    rows = db.execute(
        select(each.c.key, func.count(), usual, slow)
        .select_from(table)
        .join(each, true())
        .where(*where)
        .group_by(each.c.key)
    )
    stages = [
        {"name": n, "count": c, "usual_ms": _whole(u), "slow_ms": _whole(s)} for n, c, u, s in rows
    ]
    return sorted(stages, key=lambda s: (s["name"] == "total", -(s["usual_ms"] or 0)))


def _searches(db: Session, workspace_id: uuid.UUID, since: datetime) -> dict[str, Any]:
    where = (Search.workspace_id == workspace_id, Search.created_at >= since)
    total, empty, warned = db.execute(
        select(
            func.count(),
            func.count().filter(Search.results == 0),
            func.count().filter(func.jsonb_array_length(Search.trace["warnings"]) > 0),
        ).where(*where)
    ).one()
    stages = _stages(db, Search, Search.trace["timings"], where)
    return {"total": total, "empty": empty, "warned": warned, "stages": stages}


def _answers(db: Session, workspace_id: uuid.UUID, since: datetime) -> dict[str, Any]:
    mine = select(Conversation.id).where(Conversation.workspace_id == workspace_id)
    where = (Answer.conversation_id.in_(mine), Answer.created_at >= since)
    by_status = db.execute(
        select(Answer.status, func.count()).where(*where).group_by(Answer.status)
    )
    models = db.execute(
        select(
            Answer.model,
            func.count(),
            func.sum(Answer.input_tokens),
            func.sum(Answer.output_tokens),
            func.sum(Answer.cost_usd),
        )
        .where(*where, Answer.model != "")
        .group_by(Answer.model)
        .order_by(func.count().desc())
    )
    good, bad = db.execute(
        select(
            func.count().filter(Answer.feedback == 1), func.count().filter(Answer.feedback == -1)
        ).where(*where)
    ).one()
    names = ("model", "answers", "input_tokens", "output_tokens", "cost_usd")
    return {
        "by_status": dict(by_status.tuples().all()),
        "stages": _stages(db, Answer, Answer.timings, where),
        "models": [dict(zip(names, row, strict=True)) for row in models],
        "good": good,
        "bad": bad,
    }


def _graph(db: Session, workspace_id: uuid.UUID, since: datetime) -> dict[str, Any]:
    usual, slow = _spread(Reading.duration_ms)
    done, failed, middle, high = db.execute(
        select(
            func.count().filter(Reading.status == "done"),
            func.count().filter(Reading.status == "failed"),
            usual,
            slow,
        )
        .join(Version, Version.id == Reading.version_id)
        .where(Reading.workspace_id == workspace_id, Version.created_at >= since)
    ).one()
    return {"done": done, "failed": failed, "usual_ms": _whole(middle), "slow_ms": _whole(high)}


def _failures(db: Session, workspace_id: uuid.UUID) -> list[dict[str, Any]]:
    """Documents whose newest version failed, whenever that was."""
    versions = aliased(Version)
    newest = select(func.max(versions.number)).where(versions.document_id == Document.id)
    rows = db.execute(
        select(Document.id, Document.title, Document.kind, Version.error, Version.updated_at)
        .join(Version, Version.document_id == Document.id)
        .where(
            Document.workspace_id == workspace_id,
            Version.number == newest.scalar_subquery(),
            Version.status == "failed",
        )
        .order_by(Version.updated_at.desc())
        .limit(20)
    )
    names = ("id", "title", "kind", "error", "at")
    return [dict(zip(names, row, strict=True)) for row in rows]


# --- looking into one search ---------------------------------------------------------------


def recent(
    db: Session, workspace_id: uuid.UUID, user_id: uuid.UUID, only_problems: bool
) -> list[dict[str, Any]]:
    """The questions of one person, from the search page and from conversations."""
    query = (
        select(Search, Answer.status, Answer.feedback)
        .outerjoin(Answer, Answer.search_id == Search.id)
        .where(Search.workspace_id == workspace_id, Search.user_id == user_id)
        .order_by(Search.created_at.desc())
        .limit(50)
    )
    if only_problems:
        query = query.where(
            (Search.results == 0)
            | (func.jsonb_array_length(Search.trace["warnings"]) > 0)
            | Answer.status.in_(("insufficient", "unverified", "failed"))
            | (Answer.feedback == -1)
        )
    return [
        {
            "id": search.id,
            "query": search.query,
            "mode": search.mode,
            "results": search.results,
            "total_ms": search.trace.get("timings", {}).get("total"),
            "answer": status,
            "feedback": feedback,
            "created_at": search.created_at,
        }
        for search, status, feedback in db.execute(query)
    ]


def explain(db: Session, search: Search) -> dict[str, Any]:
    """Everything that was kept about a search. Passages that no longer exist have no text."""
    trace = search.trace
    ranks = {
        name: {id_: (rank, score) for rank, (id_, score) in enumerate(trace[name], start=1)}
        for name in ("semantic", "keyword")
    }
    ids = [entry[0] for entry in trace["results"]]
    rows = db.execute(
        select(Chunk, Document, Document.current_id == Chunk.version_id)
        .join(Version, Version.id == Chunk.version_id)
        .join(Document, Document.id == Version.document_id)
        .where(Chunk.id.in_(ids), Chunk.workspace_id == search.workspace_id)
    )
    known = {chunk.id: (chunk, document, current) for chunk, document, current in rows}
    passages = []
    for id_, score, *rest in trace["results"]:
        chunk, document, current = known.get(id_, (None, None, False))
        passages.append(
            {
                "score": score,
                "rerank": rest[0] if rest else None,
                "semantic": ranks["semantic"].get(id_),
                "keyword": ranks["keyword"].get(id_),
                "document_id": document.id if document else None,
                "title": document.title if document else None,
                "document_kind": document.kind if document else "",
                "version_id": chunk.version_id if chunk else None,
                "page": chunk.page if chunk else None,
                "start": chunk.start if chunk else 0,
                "end": chunk.end if chunk else 0,
                "quote": chunk.text[:300] if chunk else "",
                "current": bool(current),
            }
        )
    answer = db.scalar(select(Answer).where(Answer.search_id == search.id).limit(1))
    return {
        "id": search.id,
        "query": search.query,
        "mode": search.mode,
        "created_at": search.created_at,
        "timings": trace["timings"],
        "warnings": trace["warnings"],
        "words": trace["words"],
        "models": trace.get("models", {}),
        "candidates": {name: len(trace[name]) for name in ("semantic", "keyword")},
        "passages": passages,
        "answer": answer
        and {
            "conversation_id": answer.conversation_id,
            "question": answer.question,
            "status": answer.status,
            "error": answer.error,
            "model": answer.model,
            "passages_read": answer.passages_read,
            "input_tokens": answer.input_tokens,
            "output_tokens": answer.output_tokens,
            "timings": answer.timings,
        },
    }
