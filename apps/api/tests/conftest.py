"""Real PostgreSQL, Redis and S3. Each pytest worker gets its own database and bucket."""

from __future__ import annotations

import json
import os
from pathlib import Path

import dramatiq
import psycopg
import pytest

WORKER = os.environ.get("PYTEST_XDIST_WORKER", "gw0")
_BASE = os.environ["ARCHIVE_DATABASE_URL"].rsplit("/", 1)[0]
DATABASE = f"archive_{WORKER}"
os.environ["ARCHIVE_DATABASE_URL"] = f"{_BASE}/{DATABASE}"
os.environ["ARCHIVE_REDIS_URL"] = f"redis://redis:6379/{int(WORKER[2:]) + 1}"
os.environ["ARCHIVE_S3_BUCKET"] = f"test-{WORKER}"

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from archive_engine.embed import LocalEmbedder  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from archive_api import storage  # noqa: E402
from archive_api.db import get_engine, new_session  # noqa: E402
from archive_api.deps import get_redis  # noqa: E402
from archive_api.main import app  # noqa: E402
from archive_api.models import Base  # noqa: E402
from archive_api.services import pipeline  # noqa: E402
from archive_api.worker import broker  # noqa: E402

FIXTURES = Path("/app/fixtures/documents")
API = "/api/v1"


@pytest.fixture(scope="session", autouse=True)
def services():
    admin = _BASE.replace("+psycopg", "") + "/postgres"
    with psycopg.connect(admin, autocommit=True) as connection:
        connection.execute(f'drop database if exists "{DATABASE}" with (force)')
        connection.execute(f'create database "{DATABASE}"')
    command.upgrade(Config("/app/apps/api/alembic.ini"), "head")
    storage.ensure_bucket()


@pytest.fixture(autouse=True)
def clean(services):
    yield
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with get_engine().begin() as connection:
        connection.execute(text(f"truncate {tables} cascade"))
    get_redis().flushdb()


@pytest.fixture
def db():
    with new_session() as session:
        yield session


class Client(TestClient):
    """Sends the CSRF token the way the web application does."""

    user: dict

    def sign_up(self, email="ana@example.com", name="Ana") -> Client:
        body = {"name": name, "email": email, "password": "correct horse battery"}
        reply = self.post(f"{API}/auth/register", json=body)
        assert reply.status_code == 201, reply.text
        self.user = reply.json()
        self.headers["x-csrf-token"] = self.user["csrf_token"]
        return self

    def workspace(self, name="University") -> str:
        reply = self.post(f"{API}/workspaces", json={"name": name})
        assert reply.status_code == 201, reply.text
        return f"{API}/workspaces/{reply.json()['id']}"

    def invite(self, workspace: str, guest: Client, role: str) -> None:
        url = self.post(f"{workspace}/invitations", json={"role": role}).json()["url"]
        reply = guest.post(f"{API}/invitations/{url.split('#')[1]}/accept")
        assert reply.status_code == 200, reply.text

    def upload(self, workspace: str, name: str, content: bytes | None = None, **data):
        content = (FIXTURES / name).read_bytes() if content is None else content
        files = {"file": (name, content)}
        return self.post(f"{workspace}/documents/upload", files=files, data=data)


@pytest.fixture
def work():
    """Run queued jobs through a real Dramatiq worker until the queue is empty."""

    def run() -> None:
        worker = dramatiq.Worker(broker, worker_threads=1, worker_timeout=50)
        worker.start()
        try:
            for queue in ("default", "graph"):
                broker.join(queue, timeout=100_000)
            worker.join()
        finally:
            worker.stop()

    return run


@pytest.fixture
def anonymous():
    return Client(app)


@pytest.fixture
def client():
    return Client(app).sign_up()


@pytest.fixture
def other():
    return Client(app).sign_up("eve@example.com", "Eve")


_vectors: dict = {}
_read: dict[tuple[bytes, str], bytes] = {}


@pytest.fixture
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
    embed = LocalEmbedder.passages

    def remembered(self, texts):
        missing = [text for text in dict.fromkeys(texts) if text not in _vectors]
        _vectors.update(zip(missing, embed(self, missing), strict=True) if missing else ())
        return [_vectors[text] for text in texts]

    monkeypatch.setattr(LocalEmbedder, "passages", remembered)


class FakeModel:
    """Answers with what a test prepared, and keeps what it was asked."""

    name = "fake"

    def __init__(self) -> None:
        self.prompts: list[tuple[str, str]] = []
        self.replies: list = []
        self.during = None

    def stream(self, system, prompt, schema, usage, limit=4000):
        self.prompts.append((system, prompt))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        text = reply if isinstance(reply, str) else json.dumps(reply)
        for i in range(0, len(text), 20):
            if self.during:
                self.during()
            yield text[i : i + 20]
        usage.model = "fake"
        usage.input_tokens += 100
        usage.output_tokens += 10
