from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import text

from . import __doc__ as description
from . import embeddings, logs, storage
from .deps import Db, get_redis
from .middleware import BodyLimit, SecurityHeaders
from .routers import (
    analytics,
    auth,
    collections,
    conversations,
    discovery,
    documents,
    evaluation,
    graph,
    search,
    workspaces,
)
from .services import answers
from .settings import get_settings


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    await run_in_threadpool(storage.ensure_bucket)
    await run_in_threadpool(embeddings.configured)  # so the first search does not wait for it
    await run_in_threadpool(answers.recover)
    yield


logs.configure()
app = FastAPI(
    title="Archive API",
    version="1",
    description=description or "",
    # The page for reading the schema loads scripts from another site, beside the session cookie.
    docs_url=None,
    redoc_url=None,
    openapi_url="/api/openapi.json",
    lifespan=_lifespan,
)
app.add_middleware(BodyLimit, upload_limit=get_settings().max_upload_bytes)
app.add_middleware(SecurityHeaders)
app.add_middleware(logs.RequestLog)

v1 = APIRouter(prefix="/api/v1")
for module in (
    auth,
    workspaces,
    documents,
    collections,
    search,
    conversations,
    graph,
    discovery,
    evaluation,
    analytics,
):
    v1.include_router(module.router)
app.include_router(v1)


@app.get("/api/health", tags=["health"])
def health(db: Db) -> dict[str, str]:
    db.execute(text("select 1"))
    get_redis().ping()
    return {"status": "ok"}
