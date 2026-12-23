from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from conftest import Client
from sqlalchemy import delete, func, select, text, update

from archive_api import embeddings
from archive_api.main import app
from archive_api.models import Chunk, Embedding, EmbeddingSpace, Search, Step, Version, Workspace
from archive_api.services import pipeline
from archive_api.settings import get_settings

_read: dict[tuple[bytes, str], bytes] = {}


@pytest.fixture(autouse=True)
def read_each_file_once(monkeypatch):
    """Extraction has its own tests. Here its real output is kept, to save a process each time."""
    real = pipeline.run_engine

    def cached(original, kind, output):
        key = (original.read_bytes(), kind)
        if key not in _read:
            real(original, kind, output)
            _read[key] = output.read_bytes()
        output.write_bytes(_read[key])

    monkeypatch.setattr(pipeline, "run_engine", cached)


@pytest.fixture
def space(client):
    return client.workspace()


@pytest.fixture
def library(client, space, work):
    names = ("corvane-report.pdf", "maintenance-handbook.docx", "wildlife.md", "farol-pt.txt")
    ids = {name: client.upload(space, name).json()["id"] for name in names}
    work()
    return ids


def find(client, space, query, **body):
    reply = client.post(f"{space}/search", json={"query": query, **body})
    assert reply.status_code == 200, reply.text
    return reply.json()


def test_a_passage_is_found_by_meaning_and_by_words(client, space, library):
    found = find(client, space, "how many failures were there in 1974")
    first = found["items"][0]
    assert first["document"]["id"] == library["corvane-report.pdf"]
    assert first["page"] == 3 and first["section"][-1] == "5. Reliability"
    assert first["semantic"]["rank"] and first["keyword"]["rank"]
    assert "1974" in [first["text"][a:b] for a, b in first["highlights"]]
    assert [w["text"] for w in found["words"]] == ["many", "failures", "1974"]
    assert found["warnings"] == [] and found["timings"]["total"] >= 0


def test_meaning_finds_other_words(client, space, library):
    first = find(client, space, "electricity from the sun", mode="semantic")["items"][0]
    assert "solar panels" in first["text"]
    assert first["keyword"] is None


def test_words_match_other_forms_and_ignore_accents(client, space, library):
    english = find(client, space, "failure", mode="keyword")["items"]
    assert any("Failures peaked" in item["text"] for item in english)
    with_accent = find(client, space, "construído", mode="keyword")["items"]
    without = find(client, space, "construido", mode="keyword")["items"]
    assert [i["id"] for i in with_accent] == [i["id"] for i in without]


def test_passages_are_exact_slices_of_the_document(client, space, library, db):
    for chunk in db.scalars(select(Chunk)):
        assert chunk.text == chunk.version.text[chunk.start : chunk.end]


def test_highlights_stay_in_place_after_accents(client, space, work):
    note = "O faroleiro João observou a construção é não à noite antes da manutenção."
    client.post(f"{space}/notes", json={"title": "Diário", "content": note})
    work()
    item = find(client, space, "manutencao", mode="keyword")["items"][0]
    assert [item["text"][a:b] for a, b in item["highlights"]] == ["manutenção"]


def test_filters_limit_both_rankings(client, space, library):
    everything = find(client, space, "lighthouse", limit=50)
    assert len({i["document"]["id"] for i in everything["items"]}) > 1
    for filters in (
        {"kinds": ["docx"]},
        {"documents": [library["maintenance-handbook.docx"]]},
        {"author": "priya raman"},
    ):
        for mode in ("semantic", "keyword"):
            items = find(client, space, "lamp maintenance", mode=mode, filters=filters)["items"]
            assert {i["document"]["id"] for i in items} == {library["maintenance-handbook.docx"]}
    only_portuguese = find(client, space, "farol", filters={"language": "pt"})["items"]
    assert {i["document"]["id"] for i in only_portuguese} == {library["farol-pt.txt"]}


def test_a_collection_includes_the_ones_inside(client, space, library):
    parent = client.post(f"{space}/collections", json={"name": "All"}).json()["id"]
    child = client.post(f"{space}/collections", json={"name": "Birds", "parent_id": parent}).json()
    client.post(
        f"{space}/collections/{child['id']}/documents", json={"ids": [library["wildlife.md"]]}
    )
    items = find(client, space, "lighthouse rock", filters={"collections": [parent]})["items"]
    assert {i["document"]["id"] for i in items} == {library["wildlife.md"]}


def test_quotes_and_minus(client, space, library):
    exact = find(client, space, '"battery bank"')["items"]
    assert exact and all("battery bank" in i["text"].lower() for i in exact)
    without = find(client, space, "mercury -bearing", limit=50)["items"]
    assert without and not any("bearing" in i["text"].lower() for i in without)
    assert find(client, space, '"bank battery"')["items"] == []


@pytest.mark.parametrize("query", ["'", "\\", "a | b & !c", "🦅", "the of and", "-", '""', "x:*"])
def test_odd_queries_are_safe(client, space, library, query):
    find(client, space, query)


def test_nothing_from_another_workspace_is_found(client, other, space, library, db):
    theirs = other.workspace("Secret")
    note = {"title": "Failures", "content": "Failures peaked in 1974 in the secret plan."}
    other.post(f"{theirs}/notes", json=note)
    for mode in ("hybrid", "semantic", "keyword"):
        items = find(other, theirs, "failures in 1974", mode=mode)["items"]
        assert items == []  # not processed yet, and the other workspace is not an answer
    assert other.post(f"{space}/search", json={"query": "failures"}).status_code == 404
    stolen = {"documents": [library["corvane-report.pdf"]]}
    assert find(other, theirs, "failures", filters=stolen)["items"] == []


def test_a_new_version_replaces_the_passages_of_the_old_one(client, space, work):
    note = client.post(f"{space}/notes", json={"title": "Plan", "content": "Paint it green."})
    work()
    url = f"{space}/notes/{note.json()['id']}"
    client.put(url, json={"title": "Plan", "content": "Paint it purple."})
    assert find(client, space, "green paint")["items"][0]["text"] == "Paint it green."
    work()
    assert [i["text"] for i in find(client, space, "paint")["items"]] == ["Paint it purple."]


def test_equal_passages_are_computed_once(client, space, library, work, db):
    before = db.scalar(select(func.count()).select_from(Embedding))
    version = db.scalar(select(Version).where(Version.kind == "pdf"))
    client.post(f"{space}/versions/{version.id}/reprocess")
    work()
    db.expire_all()
    embed = db.get(Step, (version.id, "embed"))
    assert embed.detail["vectors"] == 0 and embed.detail["reused"] > 0
    assert db.scalar(select(func.count()).select_from(Embedding)) == before


def test_vectors_are_deleted_with_their_document(client, space, library, db):
    for document_id in library.values():
        client.delete(f"{space}/documents/{document_id}")
    assert db.scalar(select(func.count()).select_from(Embedding)) == 0
    assert db.scalar(select(func.count()).select_from(Chunk)) == 0


def test_changing_the_strategy_and_rebuilding(client, space, library, work):
    before = client.get(f"{space}/index").json()
    assert before["documents"] == 4 and before["outdated_documents"] == 0
    assert before["model"]["name"] == "multilingual-e5-small"
    chunking = {"strategy": "fixed", "size": 64, "overlap": 10}
    after = client.put(f"{space}/index", json=chunking).json()
    assert after["outdated_documents"] == 4
    assert client.post(f"{space}/index/rebuild").json() == {"documents": 4}
    assert find(client, space, "failures")["items"], "the old passages answer while it works"
    work()
    done = client.get(f"{space}/index").json()
    assert done["outdated_documents"] == 0 and done["average_tokens"] <= 64
    too_much = {"strategy": "fixed", "size": 64, "overlap": 60}
    assert client.put(f"{space}/index", json=too_much).status_code == 422


def test_only_owners_change_the_index(client, other, space):
    client.invite(space, other, "editor")
    chunking = {"strategy": "fixed", "size": 64, "overlap": 10}
    assert other.put(f"{space}/index", json=chunking).status_code == 403
    assert other.post(f"{space}/index/rebuild").status_code == 403
    assert other.get(f"{space}/index").status_code == 200


def test_the_search_is_recorded_without_the_text_it_found(client, space, library, db):
    found = find(client, space, "failures", filters={"kinds": ["pdf"]})
    entry = db.get(Search, found["id"])
    assert entry.filters == {"kinds": ["pdf"]} and entry.results == len(found["items"])
    assert entry.trace["results"][0][0] == found["items"][0]["id"]
    assert "peaked" not in json.dumps(entry.trace)


def test_the_vector_index_can_serve_the_query(client, space, library, db):
    number = db.scalar(select(EmbeddingSpace.id).order_by(EmbeddingSpace.id.desc()))
    db.execute(text("set local enable_seqscan = off"))
    db.execute(text("set local enable_sort = off"))
    plan = "\n".join(
        db.scalars(
            text(
                f"explain select digest from embeddings where space_id = {number} order by "
                "vector::vector(384) <=> (select vector::vector(384) from embeddings limit 1) limit 5"
            )
        )
    )
    assert f"ix_embeddings_space_{number}" in plan


def test_documents_from_before_search_existed_are_indexed_on_start(client, space, work, db):
    client.upload(space, "wildlife.md")
    work()
    db.execute(delete(Chunk))
    db.execute(delete(Step).where(Step.name.in_(["chunk", "embed", "index"])))
    db.commit()
    assert pipeline.recover() == 1
    work()
    assert find(client, space, "petrels")["items"]


# --- another embedding server --------------------------------------------------------------


class FakeServer(BaseHTTPRequestHandler):
    replies: list[int] = []
    seen: list[dict] = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        self.seen.append(body | {"key": self.headers["authorization"]})
        status = self.replies.pop(0) if self.replies else 200
        vectors = [
            [1.0 + ("solar" in t.lower()) * 9, 1.0 + ("petrel" in t.lower()) * 9, 1, 1, 1, 1, 1, 1]
            for t in body["input"]
        ]
        data = [{"index": i, "embedding": v} for i, v in enumerate(vectors)]
        self.send_response(status)
        self.end_headers()
        self.wfile.write(json.dumps({"data": data[::-1]}).encode())

    def log_message(self, *_):
        pass


@pytest.fixture
def remote(monkeypatch):
    server = HTTPServer(("127.0.0.1", 0), FakeServer)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    FakeServer.replies, FakeServer.seen = [], []
    for name, value in {
        "PROVIDER": "openai", "URL": f"http://127.0.0.1:{server.server_port}/v1",
        "KEY": "not-a-real-key", "MODEL": "tiny", "DIMENSIONS": "8",
    }.items():  # fmt: skip
        monkeypatch.setenv(f"ARCHIVE_EMBEDDING_{name}", value)

    def forget():
        get_settings.cache_clear()
        embeddings.get_embedder.cache_clear()

    forget()
    yield FakeServer
    server.shutdown()
    monkeypatch.undo()
    forget()


def test_another_server_can_make_the_vectors(client, space, work, remote):
    remote.replies = [503]  # and it is tried again
    client.upload(space, "wildlife.md")
    client.upload(space, "solar-briefing.pptx")
    work()
    first = find(client, space, "petrel", mode="semantic")["items"][0]
    assert first["document"]["title"] == "Birds of Corvane Rock"
    assert remote.seen[-1]["model"] == "tiny" and remote.seen[-1]["key"] == "Bearer not-a-real-key"
    remote.replies = [401]
    found = find(client, space, "petrel")
    assert "401" in found["warnings"][0] and "not-a-real-key" not in found["warnings"][0]
    assert found["items"], "words still work"


def test_changing_the_model_keeps_the_old_vectors_until_the_new_ones_are_ready(
    client, space, work, db, library, remote
):
    old = db.scalar(select(Workspace.space_id))
    before = find(client, space, "electricity from the sun", mode="semantic")
    assert before["warnings"] == [] and before["items"], "the local model still answers"
    pipeline.recover()
    work()
    db.expire_all()
    new = db.scalar(select(Workspace.space_id))
    assert new != old and db.get(EmbeddingSpace, new).model == "tiny"
    pipeline.recover()
    assert set(db.scalars(select(Embedding.space_id))) == {new}


def test_a_version_without_vectors_is_never_called_complete(client, space, work, db, remote):
    remote.replies = [400]
    client.upload(space, "wildlife.md")
    work()
    version = db.scalar(select(Version))
    assert version.status == "failed" and "embedding server refused" in version.error
    client.post(f"{space}/versions/{version.id}/retry")
    work()
    db.refresh(version)
    assert version.status == "completed"
    assert db.get(Step, (version.id, "extract")).attempts == 1


def test_viewers_search_and_strangers_do_not(client, other, space, library, db):
    client.invite(space, other, "viewer")
    assert find(other, space, "failures")["items"]
    assert Client(app).post(f"{space}/search", json={"query": "x"}).status_code == 401
    db.execute(update(Workspace).values(space_id=None))
    db.commit()
    assert find(client, space, "failures")["items"], "words work before any vector exists"
