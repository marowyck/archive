"""An optional second reading of the passages that a search found."""

from __future__ import annotations

from collections.abc import Sequence
from functools import lru_cache
from pathlib import Path
from typing import Protocol

import httpx
from archive_engine.rerank import LocalReranker

from .settings import Settings, get_settings


class RerankError(Exception):
    """Safe to show to people."""


class Reranker(Protocol):
    model: str

    def scores(self, question: str, passages: Sequence[str]) -> list[float]: ...


class RemoteReranker:
    def __init__(self, settings: Settings) -> None:
        self.model, self.url = settings.rerank_model, settings.rerank_url
        key = settings.rerank_key.get_secret_value()
        self.client = httpx.Client(
            timeout=20, headers={"authorization": f"Bearer {key}"} if key else {}
        )

    def scores(self, question: str, passages: Sequence[str]) -> list[float]:
        body = {"model": self.model, "query": question, "documents": list(passages)}
        try:
            reply = self.client.post(self.url, json=body)
            if reply.status_code != 200:
                raise RerankError(f"The reranking server answered with error {reply.status_code}.")
            found = {r["index"]: float(r["relevance_score"]) for r in reply.json()["results"]}
        except httpx.HTTPError as error:
            raise RerankError("The reranking server could not be reached.") from error
        except (KeyError, TypeError, ValueError) as error:
            raise RerankError("The reranking server sent an answer that is not valid.") from error
        if set(found) != set(range(len(passages))):
            raise RerankError("The reranking server did not score every passage.")
        return [found[i] for i in range(len(passages))]


@lru_cache(maxsize=2)
def get_reranker(provider: str) -> Reranker:
    settings = get_settings()
    if provider == "http":
        return RemoteReranker(settings)
    return LocalReranker(Path(settings.models_folder) / LocalReranker.model)


def available() -> str:
    """The provider that an evaluation can use, even when searches do not use one."""
    return get_settings().rerank_provider or "local"
