"""Writes the data of the landing page from a real workspace, so nothing on the page is invented.

Run it inside the image, because it reads the vectors from the database:

    docker compose run --rm --no-deps -T worker python - <workspace> <graph workspace> \
        < scripts/export_landing.py > apps/web/src/data/landing.json

The first workspace needs documents, conversations and evaluations. The second one needs a graph.
"""

import json
import sys
import uuid

import numpy as np
from archive_api.db import new_session
from archive_api.models import (
    Answer,
    Chunk,
    Conversation,
    Dataset,
    Document,
    Embedding,
    Evaluation,
    Evidence,
    Reading,
    Relation,
    Search,
    Step,
    Version,
    Workspace,
)
from archive_api.services import discovery, graph
from archive_api.services.search import get_embedder
from sqlalchemy import select

AROUND = 260  # characters shown on each side of a quotation


def flatten(
    vectors: np.ndarray, steps: int = 420, neighbours: float = 30
) -> np.ndarray:
    """t-SNE: passages that say similar things are drawn near each other."""
    count = len(vectors)
    distance = np.maximum(0, 2 - 2 * vectors @ vectors.T)
    np.fill_diagonal(distance, np.inf)
    low, high, beta = np.zeros(count), np.full(count, np.inf), np.full(count, 50.0)
    nearest = distance.min(1, keepdims=True)
    for _ in range(40):  # find how wide each passage looks around itself
        weight = np.exp(-(distance - nearest) * beta[:, None])
        share = weight / weight.sum(1, keepdims=True)
        entropy = -(share * np.log(share + 1e-12)).sum(1)
        wide = entropy > np.log(neighbours)
        low, high = np.where(wide, beta, low), np.where(wide, high, beta)
        beta = np.where(np.isinf(high), beta * 2, (low + high) / 2)
    wanted = ((share + share.T) / (2 * count)).astype(np.float32)
    centred = vectors - vectors.mean(0)
    axes = np.linalg.svd(centred, full_matrices=False)[2][:2]
    place = (centred @ axes.T).astype(np.float32)
    place *= 1e-2 / place.std()
    speed, gain = np.zeros_like(place), np.ones_like(place)
    for step in range(steps):
        square = (place**2).sum(1)
        near = 1 / (
            1 + np.maximum(0, square[:, None] + square[None] - 2 * place @ place.T)
        )
        np.fill_diagonal(near, 0)
        pull = (wanted * (12 if step < 120 else 1) - near / near.sum()) * near
        slope = 4 * (pull.sum(1)[:, None] * place - pull @ place)
        same = np.sign(slope) == np.sign(speed)
        gain = np.maximum(0.05, np.where(same, gain * 0.8, gain + 0.2))
        speed = (0.5 if step < 120 else 0.8) * speed - count / 12 * gain * slope
        place += speed
        place -= place.mean(0)
    edge = np.percentile(np.abs(place), 99.5, axis=0)
    return np.clip(place / edge, -1, 1)


def main(workspace_id: uuid.UUID, graph_id: uuid.UUID) -> dict:
    with new_session() as db:
        workspace = db.get_one(Workspace, workspace_id)
        documents = list(
            db.scalars(
                select(Document)
                .where(
                    Document.workspace_id == workspace_id,
                    Document.current_id.is_not(None),
                )
                .order_by(Document.published)
            )
        )
        numbers = {d.current_id: i for i, d in enumerate(documents)}
        rows = db.execute(
            select(Chunk.id, Chunk.version_id, Chunk.start, Chunk.end, Embedding.vector)
            .join(
                Embedding,
                (Chunk.workspace_id == Embedding.workspace_id)
                & (Chunk.digest == Embedding.digest),
            )
            .where(
                Chunk.workspace_id == workspace_id,
                Embedding.space_id == workspace.space_id,
            )
            .where(Chunk.version_id.in_(numbers))
            .order_by(Chunk.version_id, Chunk.position)
        ).all()
        index = {row.id: i for i, row in enumerate(rows)}

        answers = list(
            db.scalars(
                select(Answer)
                .join(Conversation)
                .where(
                    Conversation.workspace_id == workspace_id,
                    Answer.replaced.is_(False),
                )
                .order_by(Answer.created_at.desc())
            )
        )
        asked = np.stack([get_embedder("local").query(a.searched) for a in answers])
        places = flatten(
            np.concatenate([np.stack([row.vector for row in rows]), asked])
        )
        places = np.round((places + 1) * 500).astype(int).tolist()

        questions = []
        for answer, place in zip(answers, places[len(rows) :], strict=True):
            trace = db.get_one(Search, answer.search_id).trace
            ranks = [
                {id_: rank for rank, (id_, _) in enumerate(trace[name], start=1)}
                for name in ("semantic", "keyword")
            ]
            citations = []
            for c in answer.citations:
                text = db.get_one(Version, c.version_id).text
                citations.append(
                    {
                        "number": c.number,
                        "book": numbers[c.version_id],
                        "page": c.page,
                        "section": c.section[-1:] and c.section[-1],
                        "start": c.start,
                        "before": text[max(0, c.start - AROUND) : c.start],
                        "quote": text[c.start : c.end],
                        "after": text[c.end : c.end + AROUND],
                    }
                )
            questions.append(
                {
                    "question": answer.question,
                    "status": answer.status,
                    "place": place,
                    "statements": answer.statements,
                    "citations": citations,
                    "read": answer.passages_read,
                    "model": answer.model,
                    "ms": answer.timings["total"],
                    "search_ms": trace["timings"]["total"],
                    "hits": [
                        {
                            "passage": index[e[0]],
                            "semantic": ranks[0].get(e[0]),
                            "keyword": ranks[1].get(e[0]),
                            "cited": any(
                                c.version_id == rows[index[e[0]]].version_id
                                and rows[index[e[0]]].start <= c.start < rows[index[e[0]]].end
                                for c in answer.citations
                            ),
                        }
                        for e in trace["results"][:8]
                    ],
                }
            )  # fmt: skip

        books = []
        for document in documents:
            version = document.current
            steps = db.scalars(
                select(Step)
                .where(Step.version_id == version.id)
                .order_by(Step.position)
            )
            books.append(
                {
                    "title": document.title,
                    "author": document.author,
                    "year": document.published[:4],
                    "kind": document.kind,
                    "words": version.words,
                    "pages": version.pages,
                    "characters": len(version.text),
                    "steps": [
                        {"name": s.name, "status": s.status, "ms": s.duration_ms}
                        for s in steps
                    ],
                }
            )

        runs, seen = [], set()
        for run in db.scalars(
            select(Evaluation)
            .join(Dataset)
            .where(Dataset.workspace_id == workspace_id, Evaluation.status == "done")
            .order_by(Evaluation.finished_at.desc())
        ):
            key = json.dumps(run.settings, sort_keys=True)
            if key not in seen and not run.settings["answers"]:
                seen.add(key)
                runs.append({"settings": run.settings, "corpus": run.corpus, "models": run.models,
                             "metrics": run.metrics})  # fmt: skip

        found = discovery.topics(db, workspace)
        drawing = graph.explore(
            db,
            graph_id,
            kinds=[],
            relations=[],
            documents=[],
            collections=[],
            around=None,
            suspected=False,
            limit=60,
        )
        sentences = [
            {"source": source, "target": target, "kind": kind,
             "text": " ".join(text[start:end].split())}
            for source, target, kind, text, start, end in db.execute(
                select(Relation.source_id, Relation.target_id, Relation.kind, Version.text,
                       Evidence.start, Evidence.end)
                .join(Evidence, Evidence.relation_id == Relation.id)
                .join(Reading, Reading.id == Evidence.reading_id)
                .join(Version, Version.id == Reading.version_id)
                .where(Relation.workspace_id == graph_id)
                .order_by(Evidence.start)
            )
        ]  # fmt: skip
        return {
            "books": books,
            "passages": [[*places[i], numbers[row.version_id]] for i, row in enumerate(rows)],
            "tape": [
                [row.start, row.end] for row in rows if numbers[row.version_id] == TAPE
            ],
            "tape_book": TAPE,
            "questions": questions,
            "topics": [
                {"words": t["words"], "passages": t["passages"], "documents": t["documents"]}
                for t in found["topics"]
            ],
            "evaluations": runs,
            "graph": drawing,
            "sentences": sentences,
        }  # fmt: skip


TAPE = 3  # the book whose steps and passages are drawn
if __name__ == "__main__":
    result = main(uuid.UUID(sys.argv[1]), uuid.UUID(sys.argv[2]))
    json.dump(
        result, sys.stdout, ensure_ascii=False, default=str, separators=(",", ":")
    )
