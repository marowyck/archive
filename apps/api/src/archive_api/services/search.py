"""Hybrid search: meaning and words, joined by rank.

The workspace and every filter are part of both queries, so nothing outside them is ever read.
"""

from __future__ import annotations

import logging
import math
import re
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from archive_engine.fusion import fuse
from archive_engine.normalize import fold
from pgvector.sqlalchemy import Vector
from sqlalchemy import Float, Integer, Select, cast, func, literal, not_, select, text
from sqlalchemy.dialects.postgresql import ARRAY, REAL, REGCONFIG, TSQUERY
from sqlalchemy.orm import Session, contains_eager

from ..embeddings import EmbeddingError, get_embedder
from ..models import (
    Chunk,
    CollectionDocument,
    Document,
    Embedding,
    EmbeddingSpace,
    Search,
    Version,
    Workspace,
)
from ..reranking import RerankError, available, get_reranker
from ..schemas import Filters
from ..settings import get_settings
from .collections import tree_ids
from .indexing import text_config

log = logging.getLogger("archive.search")

CANDIDATES = 60  # from each ranking, before they are joined
EXACT_UP_TO = 20_000  # vectors of a workspace
MAX_WORDS = 24
# A list of references repeats the words of a subject without explaining it.
REFERENCE_WEIGHT = 0.6
WEIGHTS = cast([0.0, 0.6, 1.0, 0.0], ARRAY(REAL))  # D, C (text), B (headings), A
_PHRASE = re.compile(r'"([^"]+)"')
_EXCLUDED = re.compile(r"(?:^|\s)-(\w[\w-]*)")


@dataclass(slots=True)
class Word:
    text: str
    query: str  # the forms to look for, as a tsquery
    weight: float = 0.0  # rare words say more


@dataclass(slots=True)
class Hit:
    chunk: Chunk
    score: float
    semantic_rank: int | None = None
    similarity: float | None = None
    keyword_rank: int | None = None
    keyword_score: float | None = None
    rerank_score: float | None = None
    highlights: list[tuple[int, int]] = field(default_factory=list)


@dataclass(slots=True)
class Found:
    hits: list[Hit]
    words: list[Word]
    warnings: list[str]
    timings: dict[str, int]
    semantic: list[tuple[int, float]] = field(default_factory=list)
    keyword: list[tuple[int, float]] = field(default_factory=list)
    local: bool = True  # the similarities come from the model in the image
    coverage: float = 0.0  # share of the weight of the question that the best passages contain
    reranker: str | None = None  # the model that put the first passages in order


class Clock:
    def __init__(self) -> None:
        self.timings: dict[str, int] = {}
        self.started = self.last = time.perf_counter()

    def lap(self, name: str) -> None:
        current = time.perf_counter()
        self.timings[name] = round((current - self.last) * 1000)
        self.last = current

    def finish(self) -> dict[str, int]:
        return self.timings | {"total": round((time.perf_counter() - self.started) * 1000)}


def search(
    db: Session, workspace: Workspace, query: str, filters: Filters | None = None,
    mode: str = "hybrid", limit: int = 20, rerank: bool | None = None,
) -> Found:  # fmt: skip
    clock = Clock()
    phrases, excluded = _PHRASE.findall(query), _EXCLUDED.findall(query)
    plain = _EXCLUDED.sub(" ", query).replace('"', " ").strip()
    conditions = _conditions(db, workspace.id, filters or Filters())
    config = cast(Chunk.config, REGCONFIG)
    for phrase in phrases:
        conditions.append(Chunk.search.op("@@")(func.phraseto_tsquery(config, fold(phrase))))
    for word in excluded:
        conditions.append(not_(Chunk.search.op("@@")(func.plainto_tsquery(config, fold(word)))))

    warnings: list[str] = []
    semantic: list[tuple[int, float]] = []
    keyword: list[tuple[int, float]] = []
    words = _words(db, workspace.id, plain)
    clock.lap("prepare")
    if mode != "keyword" and plain:
        semantic = _semantic(db, workspace, plain, conditions, warnings, clock)
    if mode != "semantic" or warnings:
        keyword = _keyword(db, words, conditions)
        clock.lap("keyword")

    semantic_place = {id_: (i, s) for i, (id_, s) in enumerate(semantic, start=1)}
    keyword_place = {id_: (i, s) for i, (id_, s) in enumerate(keyword, start=1)}
    fused = fuse({"semantic": [i for i, _ in semantic], "keyword": [i for i, _ in keyword]})
    chunks = _load(db, [id_ for id_, _ in fused])
    hits = [
        Hit(
            chunk=chunks[id_],
            score=score * (REFERENCE_WEIGHT if chunks[id_].kind == "reference" else 1),
            semantic_rank=semantic_place.get(id_, (None, None))[0],
            similarity=semantic_place.get(id_, (None, None))[1],
            keyword_rank=keyword_place.get(id_, (None, None))[0],
            keyword_score=keyword_place.get(id_, (None, None))[1],
        )
        for id_, score in fused
        if id_ in chunks
    ]
    hits.sort(key=lambda hit: -hit.score)
    clock.lap("join")
    provider = get_settings().rerank_provider if rerank is None else rerank and available()
    reranker = None
    if provider and plain:
        reranker = _rerank(provider, plain, hits, warnings)
        clock.lap("rerank")
    hits = hits[:limit]
    _highlight(db, hits, words)
    clock.lap("load")
    return Found(
        hits, words, warnings, clock.finish(), semantic, keyword,
        local=get_settings().embedding_provider == "local",
        coverage=_coverage(hits, words), reranker=reranker,
    )  # fmt: skip


def _rerank(provider: str, query: str, hits: list[Hit], warnings: list[str]) -> str | None:
    """Puts the first passages in the order of a model that reads them with the question."""
    top = hits[: get_settings().rerank_passages]
    if len(top) < 2:
        return None
    try:
        passages = [f"{hit.chunk.context}\n{hit.chunk.text}".strip() for hit in top]
        model = get_reranker(provider)
        scores = model.scores(query, passages)
    except RerankError as error:
        warnings.append(f"The results were not reranked. {error}")
        return None
    for hit, score in zip(top, scores, strict=True):
        hit.rerank_score = score
    hits[: len(top)] = sorted(top, key=lambda hit: -(hit.rerank_score or 0))
    return model.model


def _coverage(hits: list[Hit], words: list[Word]) -> float:
    """From the highlights, so a word counts in any of its forms."""
    total = sum(word.weight for word in words)
    if not total:
        return 0.0
    seen = {
        fold(hit.chunk.text[start:end]).lower() for hit in hits[:5] for start, end in hit.highlights
    }
    # Two forms of a word share their beginning: "failure" and "failures".
    found = [w for w in words if any(s[:5] == w.text[:5] for s in seen)]
    return sum(word.weight for word in found) / total


# Measured with multilingual-e5-small, whose scores are all high. See docs/search.md.
CLEARLY_CLOSE, CLEARLY_FAR = 0.82, 0.77


def is_enough(found: Found) -> bool:
    """Whether the passages have something to do with the question, before a model reads them.

    It only stops the clear cases. The model can still say that the passages do not answer.
    """
    if not found.hits:
        return False
    best = max((s for _, s in found.semantic), default=None)
    if best is None or not found.local or best >= CLEARLY_CLOSE:
        return True
    return best >= CLEARLY_FAR or found.coverage >= 0.5


def _conditions(db: Session, workspace_id: uuid.UUID, filters: Filters) -> list[Any]:
    """For queries that join chunks with the documents they are the current version of."""
    found: list[Any] = [Chunk.workspace_id == workspace_id, Document.workspace_id == workspace_id]
    if filters.collections:
        inside = select(CollectionDocument.document_id).where(
            CollectionDocument.collection_id.in_(tree_ids(db, workspace_id, filters.collections))
        )
        # A chosen document counts even when it is outside of the chosen collections.
        found.append(Document.id.in_(inside) | Document.id.in_(filters.documents))
    elif filters.documents:
        found.append(Document.id.in_(filters.documents))
    if filters.kinds:
        found.append(Document.kind.in_(filters.kinds))
    if filters.tags:
        found.append(Document.tags.contains(filters.tags))
    if filters.category:
        found.append(Document.category == filters.category)
    if filters.author:
        found.append(func.lower(Document.author) == filters.author.lower())
    if filters.since:
        found.append(Document.published >= filters.since)
    if filters.until:
        found += [Document.published != "", Document.published <= filters.until]
    if filters.language:
        language = select(Version.id).where(Version.language == filters.language)
        found.append(Chunk.version_id.in_(language))
    return found


def _current(query: Select[Any]) -> Select[Any]:
    return query.join(Document, Document.current_id == Chunk.version_id)


# --- by meaning ----------------------------------------------------------------------------


def _semantic(
    db: Session, workspace: Workspace, query: str, conditions: list[Any], warnings: list[str],
    clock: Clock,
) -> list[tuple[int, float]]:  # fmt: skip
    space = db.get(EmbeddingSpace, workspace.space_id) if workspace.space_id else None
    if space is None:
        return []
    provider = get_settings().embedding_provider
    embedder = get_embedder("local" if space.provider == "local" else provider)
    if (embedder.model, embedder.dimensions) != (space.model, space.dimensions):
        warnings.append(
            "The model changed, so this search used only words until the index is ready."
        )
        return []
    try:
        vector = embedder.query(query)
    except EmbeddingError as error:
        warnings.append(f"This search used only words. {error}")
        return []
    clock.lap("embed_query")
    with distance_to(db, space, workspace.id, vector) as distance:
        nearest = (
            _current(
                select(Chunk.id, (1 - distance).label("similarity")).select_from(Embedding).join(
                    Chunk,
                    (Chunk.workspace_id == Embedding.workspace_id) & (Chunk.digest == Embedding.digest),
                )
            )
            .where(
                # Written in the query, not sent as a parameter: the index of each space depends on it.
                Embedding.space_id == literal(space.id, Integer, literal_execute=True),
                Embedding.workspace_id == workspace.id,
                *conditions,
            )
            .order_by(distance)
            .limit(CANDIDATES)
        )  # fmt: skip
        rows = [(id_, float(similarity)) for id_, similarity in db.execute(nearest)]
    clock.lap("semantic")
    return rows


@contextmanager
def distance_to(
    db: Session, space: EmbeddingSpace, workspace_id: uuid.UUID, vector: np.ndarray
) -> Iterator[Any]:
    """How far each vector is. A workspace of normal size is compared in full.

    That is exact and quick. The index is shared by every workspace, so reading it for a small one
    means walking over the vectors of the others, and it can end before enough of them match.
    """
    mine = select(func.count()).where(
        Embedding.space_id == space.id, Embedding.workspace_id == workspace_id
    )
    if (db.scalar(mine) or 0) > EXACT_UP_TO:
        # Filters are applied while the index is read, so keep reading until enough rows match.
        db.execute(text("set local hnsw.iterative_scan = strict_order"))
        db.execute(text(f"set local hnsw.ef_search = {CANDIDATES * 2}"))
        yield cast(Embedding.vector, Vector(space.dimensions)).cosine_distance(vector)
        return
    # Just after an import PostgreSQL expects one row here, and would compare every passage with
    # every vector to join them: seconds instead of milliseconds.
    db.execute(text("set local enable_nestloop = off"))
    # The index is on the column with its size, so without the cast it is not used.
    yield Embedding.vector.cosine_distance(vector)
    db.execute(text("set local enable_nestloop = on"))


# --- by words ------------------------------------------------------------------------------


def _words(db: Session, workspace_id: uuid.UUID, query: str) -> list[Word]:
    """Each word in the form it has in every language of the workspace, and how rare it is."""
    parts = [part.strip(".,;:!?()[]{}'“”‘’«»") for part in fold(query).lower().split()]
    parts = [part for part in dict.fromkeys(parts) if part][:MAX_WORDS]
    if not parts:
        return []
    languages = db.scalars(
        select(Version.language)
        .join(Document, Document.current_id == Version.id)
        .where(Document.workspace_id == workspace_id)
        .distinct()
    )
    configs = {text_config(language) for language in languages} or {"simple"}
    forms = [
        func.tsvector_to_array(func.to_tsvector(cast(literal(config), REGCONFIG), literal(part)))
        for part in parts
        for config in sorted(configs)
    ]
    row = iter(db.execute(select(*forms)).one())
    words, common = [], []
    for part in parts:
        each = [next(row) for _ in configs]
        found = dict.fromkeys(form for forms in each for form in forms)
        if found:
            # "how" has no form in English, so it says nothing even if Portuguese keeps it.
            chosen = words if all(each) else common
            chosen.append(Word(part, " | ".join(map(_quote, found))))
    words = words or common
    if not words:
        return []
    matches = [func.count().filter(_matches(word)) for word in words]
    total = select(func.count(), *matches).where(Chunk.workspace_id == workspace_id)
    count, *frequencies = db.execute(_current(total.select_from(Chunk))).one()
    for word, frequency in zip(words, frequencies, strict=True):
        word.weight = math.log(1 + (count - frequency + 0.5) / (frequency + 0.5))
    return words


def _quote(lexeme: str) -> str:
    return "'" + lexeme.replace("\\", "\\\\").replace("'", "''") + "'"


def _matches(word: Word) -> Any:
    return Chunk.search.op("@@")(cast(word.query, TSQUERY))


def _any(words: list[Word]) -> Any:
    return cast(" | ".join(word.query for word in words), TSQUERY)


def _keyword(db: Session, words: list[Word], conditions: list[Any]) -> list[tuple[int, float]]:
    """Like BM25: repeated words count less each time, and rare words count more."""
    if not words:
        return []
    title = func.to_tsvector(cast(Chunk.config, REGCONFIG), Document.title)
    parts = []
    for word in words:
        lexemes = cast(word.query, TSQUERY)
        parts.append(word.weight * func.ts_rank(WEIGHTS, Chunk.search, lexemes))
        parts.append(word.weight * 0.2 * cast(cast(title.op("@@")(lexemes), Integer), Float))
    score = sum(parts[1:], parts[0]).label("score")
    query = (
        _current(select(Chunk.id, score))
        .where(Chunk.search.op("@@")(_any(words)), *conditions)
        .order_by(score.desc(), Chunk.id)
        .limit(CANDIDATES)
    )
    return [(id_, float(value)) for id_, value in db.execute(query)]


# --- presenting ----------------------------------------------------------------------------


def _load(db: Session, ids: list[int]) -> dict[int, Chunk]:
    query = (
        select(Chunk)
        .where(Chunk.id.in_(ids))
        .join(Chunk.version)
        .join(Version.document)
        .options(contains_eager(Chunk.version).contains_eager(Version.document))
    )
    return {chunk.id: chunk for chunk in db.scalars(query)}


_ON, _OFF = "\x02", "\x03"


def _highlight(db: Session, hits: list[Hit], words: list[Word]) -> None:
    """Asks the database which words matched, because it knows the forms of each word."""
    if not hits or not words:
        return
    options = f"HighlightAll=true, StartSel={_ON}, StopSel={_OFF}"
    marked = db.execute(
        select(
            *(
                func.ts_headline(
                    cast(literal(hit.chunk.config), REGCONFIG), fold(hit.chunk.text), _any(words),
                    options,
                )
                for hit in hits
            )
        )
    ).one()  # fmt: skip
    for hit, value in zip(hits, marked, strict=True):
        position = start = 0
        for character in value:
            if character == _ON:
                start = position
            elif character == _OFF:
                hit.highlights.append((start, position))
            else:
                position += 1


def hit_out(hit: Hit) -> dict[str, Any]:
    chunk, document = hit.chunk, hit.chunk.version.document
    names = ("id", "version_id", "position", "kind", "text", "context", "section", "page",
             "last_page", "location", "start", "end", "tokens")  # fmt: skip
    return {name: getattr(chunk, name) for name in names} | {
        "document": {
            "id": document.id,
            "title": document.title,
            "author": document.author,
            "kind": document.kind,
        },
        "highlights": hit.highlights,
        "score": hit.score,
        "rerank": hit.rerank_score,
        "semantic": hit.semantic_rank and {"rank": hit.semantic_rank, "similarity": hit.similarity},
        "keyword": hit.keyword_rank and {"rank": hit.keyword_rank, "score": hit.keyword_score},
    }


def record(
    db: Session, workspace: Workspace, user_id: uuid.UUID, query: str, mode: str,
    filters: Filters, found: Found,
) -> Search:  # fmt: skip
    """Ranks and scores are kept, never the text of a passage."""
    space = db.get(EmbeddingSpace, workspace.space_id) if workspace.space_id else None
    trace = {
        "timings": found.timings,
        "warnings": found.warnings,
        "words": [{"text": w.text, "weight": round(w.weight, 3)} for w in found.words],
        "semantic": [[id_, round(s, 4)] for id_, s in found.semantic],
        "keyword": [[id_, round(s, 4)] for id_, s in found.keyword],
        "results": [
            [hit.chunk.id, round(hit.score, 5)]
            + ([] if hit.rerank_score is None else [round(hit.rerank_score, 4)])
            for hit in found.hits
        ],
        "models": {
            "embedding": space.model if space and found.semantic else None,
            "reranker": found.reranker,
        },
    }
    entry = Search(
        workspace_id=workspace.id, user_id=user_id, query=query, mode=mode,
        filters=filters.model_dump(mode="json", exclude_defaults=True), results=len(found.hits),
        trace=trace,
    )  # fmt: skip
    db.add(entry)
    db.commit()
    return entry
