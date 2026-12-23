"""Times searches and pages in a large workspace. Uses a database of its own, made only for this.

    docker compose -f compose.test.yml run --rm -T test python - [passages] < scripts/measure_volume.py

Texts and vectors are made up, because only speed is measured here, and how often the index finds
the same passages as an exact comparison. Real questions and answers are in the page Quality.
"""

import logging
import os
import sys
import time
import uuid

import numpy as np
import psycopg

TOTAL = int(sys.argv[1]) if len(sys.argv) > 1 else 50_000
EACH = 50  # passages of a document
base = os.environ["ARCHIVE_DATABASE_URL"].rsplit("/", 1)[0]
os.environ["ARCHIVE_DATABASE_URL"] = f"{base}/archive_volume"
os.environ["ARCHIVE_REDIS_URL"] = "redis://redis:6379/14"
plain = base.replace("+psycopg", "")
with psycopg.connect(f"{plain}/postgres", autocommit=True) as admin:
    admin.execute("drop database if exists archive_volume with (force)")
    admin.execute("create database archive_volume")

from alembic import command
from alembic.config import Config
from archive_api.db import new_session
from archive_api.main import app
from archive_api.models import Workspace
from archive_api.services import indexing
from archive_api.services import search as searching
from fastapi.testclient import TestClient

logging.disable(logging.WARNING)
command.upgrade(Config("/app/apps/api/alembic.ini"), "head")
client = TestClient(app)
person = {
    "name": "Volume",
    "email": "volume@example.com",
    "password": "correct horse battery",
}
client.headers["x-csrf-token"] = client.post(
    "/api/v1/auth/register", json=person
).json()["csrf_token"]
workspace = client.post("/api/v1/workspaces", json={"name": "Large"}).json()["id"]
address = f"/api/v1/workspaces/{workspace}"

random = np.random.default_rng(7)
letters = np.array(list("abcdefghilmnoprstuvz"))
WORDS = [
    "".join(random.choice(letters, size)) for size in random.integers(3, 11, 20_000)
]
often = 1 / np.arange(
    1, len(WORDS) + 1
)  # as in real texts, a few words are most of them
often /= often.sum()
middles = random.normal(size=(300, 384))


def near(middle: np.ndarray, count: int) -> np.ndarray:
    vectors = middle + random.normal(size=(count, 384)) * 1.2
    return (vectors / np.linalg.norm(vectors, axis=1, keepdims=True)).astype(np.float32)


with new_session() as db:
    space = indexing.configured_space(db)
    db.get_one(Workspace, uuid.UUID(workspace)).space_id = space.id
    db.commit()
    space_id, index = space.id, f"ix_embeddings_space_{space.id}"

started = time.perf_counter()
vectors = []
with psycopg.connect(f"{plain}/archive_volume") as raw:
    definition = raw.execute(
        "select indexname, indexdef from pg_indexes where indexdef like '%hnsw%'"
    )
    name, make_index = definition.fetchone()
    raw.execute(f'drop index "{name}"')
    documents, versions = [], []
    for number in range(TOTAL // EACH):
        documents.append((uuid.uuid4(), f"Document {number}"))
        versions.append(uuid.uuid4())
    with raw.cursor().copy("copy documents (id, workspace_id, source, kind, title, title_edited, "
        "author, category, tags, published, created_at, updated_at) from stdin") as copy:  # fmt: skip
        for id_, title in documents:
            copy.write_row((id_, workspace, "upload", "txt", title, True, "", "", "{}", "",
                            "2026-01-01", "2026-01-01"))  # fmt: skip
    with raw.cursor().copy("copy versions (id, document_id, number, status, error, size, filename, "
        "kind, media_type, words, language, text, details, warnings, engine, chunking, created_at, "
        "updated_at) from stdin") as copy:  # fmt: skip
        for id_, (document, title) in zip(versions, documents, strict=True):
            copy.write_row((id_, document, 1, "completed", "", 1, title, "txt", "text/plain", 1,
                            "en", "", "{}", "[]", "1", "{}", "2026-01-01", "2026-01-01"))  # fmt: skip
    raw.execute(
        "update documents d set current_id = v.id from versions v where v.document_id = d.id"
    )
    raw.execute(
        "create temp table fresh (version_id uuid, position int, text text, digest text)"
    )
    texts = random.choice(len(WORDS), size=(TOTAL, 80), p=often)
    with raw.cursor().copy("copy fresh from stdin") as copy:
        for i in range(TOTAL):
            words = " ".join(WORDS[w] for w in texts[i])
            copy.write_row((versions[i // EACH], i % EACH, words, f"{i:064d}"))
    raw.execute(
        "insert into chunks (workspace_id, version_id, position, kind, text, context, section, "
        'location, start, "end", tokens, config, digest, search) select %s, version_id, position, '
        "'text', text, '', '[]', '', 0, 1, 100, 'english', digest, "
        "setweight(to_tsvector('english', text), 'C') from fresh",
        (workspace,),
    )
    with raw.cursor().copy(
        "copy embeddings (space_id, workspace_id, digest, vector) from stdin"
    ) as copy:
        for first in range(0, TOTAL, EACH):
            block = near(middles[random.integers(len(middles))], EACH)
            vectors.append(block)
            for i, vector in enumerate(block):
                copy.write_row((space_id, workspace, f"{first + i:064d}",
                                "[" + ",".join(f"{x:.5f}" for x in vector) + "]"))  # fmt: skip
    raw.commit()
    filled = time.perf_counter()
    raw.execute("set maintenance_work_mem = '256MB'")
    raw.execute(
        "set max_parallel_maintenance_workers = 0"
    )  # the shared memory of the test is small
    raw.execute(make_index)
    raw.commit()
    indexed = time.perf_counter()
    raw.autocommit = True
    raw.execute("analyze")
print(f"{TOTAL:,} passages in {TOTAL // EACH:,} documents. Filled in {filled - started:.0f} s, "
      f"vector index made in {indexed - filled:.0f} s.", flush=True)  # fmt: skip


class Queries:
    """Stands in for the model, whose time does not depend on the size of the workspace."""

    model, dimensions = space.model, space.dimensions
    vector = near(middles[0], 1)[0]

    def query(self, text: str) -> np.ndarray:
        return self.vector


stand_in = Queries()
searching.get_embedder = lambda *_: stand_in
everything = np.concatenate(vectors)


def report(name: str, times: list[float], extra: str = "") -> None:
    print(f"{name:<34} usual {np.median(times):6.0f} ms   19 of 20 {np.percentile(times, 95):6.0f} ms{extra}", flush=True)  # fmt: skip


for mode in ("semantic", "keyword", "hybrid"):
    times, same = [], []
    for turn in range(25):
        stand_in.vector = near(middles[turn * 7], 1)[0]
        question = " ".join(WORDS[w] for w in random.integers(20, 6000, 6))
        with new_session() as db:
            place = db.get_one(Workspace, uuid.UUID(workspace))
            begin = time.perf_counter()
            found = searching.search(db, place, question, mode=mode, limit=20)
            times.append((time.perf_counter() - begin) * 1000)
            if mode == "semantic":
                best = set(np.argsort(-everything @ stand_in.vector)[:10].tolist())
                same.append(
                    len(best & {int(h.chunk.digest) for h in found.hits[:10]}) / 10
                )
    report(
        f"Search, {mode}",
        times,
        f"   {np.mean(same):.0%} of the exact first 10" if same else "",
    )

for name, path in {
    "Library, first page": "/documents?limit=50", "Library, last page": f"/documents?limit=50&offset={TOTAL // EACH - 50}",
    "Library, by title": "/documents?q=Document+77", "Filters": "/facets", "Overview": "",
    "Processing queue": "/queue", "Analytics": "/analytics?days=30", "Index": "/index", "Topics": "/topics",
}.items():  # fmt: skip
    times = []
    for _ in range(1 if name == "Topics" else 10):
        begin = time.perf_counter()
        reply = client.get(address + path)
        times.append((time.perf_counter() - begin) * 1000)
        assert reply.status_code == 200, (path, reply.text[:300])
    report(name, times)
with psycopg.connect(f"{plain}/postgres", autocommit=True) as admin:
    admin.execute("drop database archive_volume with (force)")
