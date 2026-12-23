"""Runs a version through every step, and picks up where a stopped worker left off.

Each step replaces its own output, so running one twice gives the same result as running it once.
"""

from __future__ import annotations

import json
import logging
import os
import signal
import subprocess
import sys
import tempfile
import time
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

import archive_engine
from archive_engine.sniff import Refused
from sqlalchemy import delete, func, insert, select
from sqlalchemy.orm import Session

from .. import fetch, storage
from ..db import get_engine, new_session
from ..embeddings import EmbeddingError
from ..models import Block, Document, Step, Version, now
from ..settings import get_settings
from . import graph, indexing
from .documents import TERMINAL, Duplicate, fetch_original, store_file

log = logging.getLogger("archive.pipeline")

# Status while a step runs. The order is the order of the pipeline.
STEPS: dict[str, str] = {
    "fetch": "processing",
    "store": "processing",
    "extract": "extracting",
    "ocr": "extracting",
    "normalize": "extracting",
    "metadata": "extracting",
    "chunk": "chunking",
    "embed": "embedding",
    "index": "indexing",
}
ORDER = list(STEPS)


class StepError(Exception):
    """Something about the document itself. Trying again would not help by itself."""


def record(
    db: Session, version: Version, name: str, status: str,
    duration_ms: int | None = None, detail: dict[str, Any] | None = None, error: str = "",
) -> None:  # fmt: skip
    step = db.get(Step, (version.id, name))
    if step is None:
        step = Step(version_id=version.id, name=name, position=ORDER.index(name), attempts=1)
        db.add(step)
    elif status == "running":
        step.attempts += 1
    if status == "running":
        step.started_at = now()
    step.status, step.duration_ms, step.detail, step.error = (
        status,
        duration_ms,
        detail or {},
        error,
    )


def enqueue(db: Session, version: Version) -> None:
    from ..worker import process_version

    version.status, version.error, version.finished_at = "queued", "", None
    version.updated_at = now()
    db.commit()
    process_version.send(str(version.id))


def execute(version_id: uuid.UUID) -> None:
    """One worker per version. The lock goes away with the connection if the worker dies."""
    with get_engine().connect() as connection:
        key = version_id.int & (2**63 - 1)
        if not connection.scalar(select(func.pg_try_advisory_lock(key))):
            return
        try:
            with new_session() as db:
                version = db.get(Version, version_id)
                if version is not None and version.status not in TERMINAL:
                    _run(db, version)
        finally:
            connection.execute(select(func.pg_advisory_unlock(key)))
            connection.commit()


def _run(db: Session, version: Version) -> None:
    done = {s.name for s in version.steps if s.status in ("done", "skipped")}
    name = ""
    try:
        for name, action in ACTIONS.items():
            if name in done:
                continue
            version.status, version.updated_at = STEPS[name], now()
            record(db, version, name, "running")
            db.commit()
            started = time.perf_counter()
            detail = action(db, version)
            elapsed = round((time.perf_counter() - started) * 1000)
            record(db, version, name, "skipped" if detail is None else "done", elapsed, detail)
            db.commit()
        _complete(db, version)
    except Exception as error:
        db.rollback()
        known = isinstance(error, (StepError, Refused, Duplicate, fetch.FetchError, EmbeddingError))
        message = str(error) if known else "Something went wrong in this step. Try again."
        if not known:
            log.exception("step failed", extra={"version": str(version.id), "step": name})
        record(db, version, name, "failed", error=message)
        version.status, version.error, version.finished_at = "failed", message, now()
        db.commit()


def _complete(db: Session, version: Version) -> None:
    document = version.document
    db.refresh(document, with_for_update=True)
    current = document.current
    if current is None or current.number <= version.number:
        document.current_id, document.kind = version.id, version.kind
        details = version.details
        if details.get("title") and not document.title_edited:
            document.title = details["title"][:300]
        document.author = document.author or details.get("author", "")[:300]
        document.published = document.published or details.get("created", "")[:10]
        document.updated_at = now()
    version.status, version.finished_at = "completed", now()
    db.commit()
    if document.current_id == version.id:
        graph.follow(db, version)


# --- steps ---------------------------------------------------------------------------------


def _fetch(db: Session, version: Version) -> dict[str, Any] | None:
    if version.digest or version.document.source != "web":
        return None
    document = version.document
    with tempfile.TemporaryFile() as body:
        url, content_type = fetch.download(str(document.url), body, get_settings().max_page_bytes)
        if "html" in content_type:
            version.filename = "page.html"
        elif not Path(version.filename).suffix and "text/plain" in content_type:
            version.filename += ".txt"
        body.seek(0)
        store_file(db, document.workspace_id, version, body)
    return {"url": url, "content_type": content_type[:100], "bytes": version.size}


def _store(db: Session, version: Version) -> dict[str, Any]:
    key = storage.original_key(version.document.workspace_id, str(version.digest))
    if not storage.exists(key):
        raise StepError("The original file is missing from storage. Upload it again.")
    return {"sha256": version.digest, "bytes": version.size, "type": version.media_type}


def _extract(db: Session, version: Version) -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as folder:
        original, output = Path(folder) / "original", Path(folder) / "output.json"
        fetch_original(version, version.document.workspace_id, original)
        run_engine(original, version.kind, output)
        found = json.loads(output.read_text("utf-8"))
    db.execute(delete(Block).where(Block.version_id == version.id))
    names = (
        "kind",
        "level",
        "text",
        "page",
        "location",
        "section",
        "rows",
        "lines",
        "start",
        "end",
    )
    rows = [
        {"version_id": version.id, "position": i} | {name: block[name] for name in names}
        for i, block in enumerate(found["blocks"])
    ]
    for i in range(0, len(rows), 1000):
        db.execute(insert(Block), rows[i : i + 1000])
    details = found["metadata"]
    version.text, version.pages, version.warnings = found["text"], found["pages"], found["warnings"]
    version.words = details.pop("words", 0)
    version.language = details.pop("language", "")
    version.details = details
    version.engine = archive_engine.__version__
    times, scans = found["timings"], found["ocr_pages"]
    # These three run inside the same process as the extraction, which measured them.
    record(
        db,
        version,
        "ocr",
        "done" if scans else "skipped",
        times.get("ocr") if scans else None,
        {"pages": scans} if scans else {},
    )
    record(
        db, version, "normalize", "done", times.get("normalize"), {"characters": len(version.text)}
    )
    record(db, version, "metadata", "done", times.get("metadata"), {"found": sorted(details)})
    if not rows:
        raise StepError("No text was found in this document.")
    return {"blocks": len(rows), "pages": version.pages, "engine_ms": times.get("extract")}


ACTIONS: dict[str, Callable[[Session, Version], dict[str, Any] | None]] = {
    "fetch": _fetch,
    "store": _store,
    "extract": _extract,
    "chunk": indexing.chunk_version,
    "embed": indexing.embed_version,
    "index": indexing.check_version,
}


def run_engine(original: Path, kind: str, output: Path) -> None:
    """In its own process: no secrets in its environment, and limits on time and memory."""
    settings = get_settings()
    command = [
        sys.executable, "-m", "archive_engine", str(original), kind, str(output),
        "--memory", str(settings.extraction_memory_mb), "--ocr", settings.ocr_languages,
    ]  # fmt: skip
    environment = {"PATH": os.environ.get("PATH", ""), "HOME": "/tmp", "LANG": "C.UTF-8",
                   "PYTHONDONTWRITEBYTECODE": "1", "OMP_THREAD_LIMIT": "1"}  # fmt: skip
    process = subprocess.Popen(
        command, env=environment, cwd=output.parent, stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE, text=True, start_new_session=True,
    )  # fmt: skip
    try:
        _, errors = process.communicate(timeout=settings.extraction_seconds)
    except subprocess.TimeoutExpired as error:
        raise StepError("Reading this document took too long, so it was stopped.") from error
    finally:
        if process.poll() is None:  # also when this worker is told to stop
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
    if process.returncode == 2:
        raise StepError(errors.strip()[:500])
    if process.returncode != 0:
        log.error("engine failed", extra={"code": process.returncode, "stderr": errors[-2000:]})
        if "MemoryError" in errors or process.returncode < 0:
            raise StepError("This document needs more memory than the limit allows.")
        raise StepError("This document could not be read. It may be damaged.")


def restart(db: Session, version: Version, first: str) -> None:
    """Forget a step and everything after it, then queue the version again."""
    names = ORDER[ORDER.index(first) :]
    db.execute(delete(Step).where(Step.version_id == version.id, Step.name.in_(names)))
    db.expire(version, ["steps"])
    enqueue(db, version)


def rebuild(db: Session, workspace_id: uuid.UUID) -> int:
    """Split and index every document again. Searches use the old passages until each one ends."""
    versions = db.scalars(
        select(Version)
        .join(Document, Document.current_id == Version.id)
        .where(Document.workspace_id == workspace_id, Version.status == "completed")
    ).all()
    for version in versions:
        restart(db, version, "chunk")
    return len(versions)


def first_unfinished(version: Version) -> str:
    done = {s.name for s in version.steps if s.status in ("done", "skipped")}
    return next((name for name in ACTIONS if name not in done), ORDER[-1])


def recover() -> int:
    """Queue again what was in progress when everything stopped. The lock makes repeats harmless."""
    from ..worker import process_version

    with new_session() as db:
        waiting = db.scalars(select(Version.id).where(Version.status.not_in(TERMINAL))).all()
        unsearchable = [(version, "chunk") for version in indexing.never_indexed(db)]
        outdated = [(version, "embed") for version in indexing.outdated_versions(db)]
        for version, step in unsearchable + outdated:
            restart(db, version, step)
        indexing.forget_unused_vectors(db)
    for version_id in waiting:
        process_version.send(str(version_id))
    return len(waiting) + len(unsearchable) + len(outdated)


def document_versions(db: Session, document: Document) -> list[Version]:
    query = select(Version).where(Version.document_id == document.id)
    return list(db.scalars(query.order_by(Version.number.desc())))
