"""Where vectors come from: the model in the image, or a server that speaks the OpenAI format."""

from __future__ import annotations

import time
from collections.abc import Sequence
from functools import lru_cache
from pathlib import Path
from typing import Protocol

import httpx
import numpy as np
from archive_engine.chunk import token_starts
from archive_engine.embed import LocalEmbedder, normalize

from .settings import Settings, get_settings


class EmbeddingError(Exception):
    """Safe to show to people."""


class Embedder(Protocol):
    model: str
    dimensions: int

    def token_starts(self, text: str) -> list[int]: ...
    def passages(self, texts: Sequence[str]) -> np.ndarray: ...
    def query(self, text: str) -> np.ndarray: ...


class RemoteEmbedder:
    def __init__(self, settings: Settings) -> None:
        self.model = settings.embedding_model
        self.dimensions = settings.embedding_dimensions
        self.url = settings.embedding_url.rstrip("/") + "/embeddings"
        key = settings.embedding_key.get_secret_value()
        self.client = httpx.Client(
            timeout=60, headers={"authorization": f"Bearer {key}"} if key else {}
        )

    def token_starts(self, text: str) -> list[int]:
        return token_starts(text)  # each server counts in its own way, so this is an estimate

    def passages(self, texts: Sequence[str]) -> np.ndarray:
        parts = [self._ask(list(texts[i : i + 64])) for i in range(0, len(texts), 64)]
        return np.concatenate(parts)

    def query(self, text: str) -> np.ndarray:
        return self._ask([text])[0]

    def _ask(self, texts: list[str], attempts: int = 4) -> np.ndarray:
        for attempt in range(1, attempts + 1):
            try:
                reply = self.client.post(self.url, json={"model": self.model, "input": texts})
                if reply.status_code == 200:
                    return self._read(reply, len(texts))
                if reply.status_code < 500 and reply.status_code != 429:
                    raise EmbeddingError(
                        f"The embedding server refused the request ({reply.status_code}). "
                        "Check the address, the model and the key."
                    )
            except httpx.HTTPError:
                pass
            if attempt < attempts:
                time.sleep(2**attempt / 4)
        raise EmbeddingError("The embedding server is not responding. Try again later.")

    def _read(self, reply: httpx.Response, expected: int) -> np.ndarray:
        try:
            data = sorted(reply.json()["data"], key=lambda item: item["index"])
            vectors = np.array([item["embedding"] for item in data], dtype=np.float32)
        except (KeyError, TypeError, ValueError) as error:
            raise EmbeddingError(
                "The embedding server sent an answer that is not valid."
            ) from error
        if vectors.shape != (expected, self.dimensions):
            raise EmbeddingError(
                f"Expected {self.dimensions} dimensions and got {vectors.shape[-1]}. "
                "Check ARCHIVE_EMBEDDING_DIMENSIONS."
            )
        return normalize(vectors)


@lru_cache(maxsize=2)
def get_embedder(provider: str) -> Embedder:
    settings = get_settings()
    if provider == "openai":
        return RemoteEmbedder(settings)
    return LocalEmbedder(Path(settings.models_folder) / LocalEmbedder.model)


def configured() -> Embedder:
    return get_embedder(get_settings().embedding_provider)
