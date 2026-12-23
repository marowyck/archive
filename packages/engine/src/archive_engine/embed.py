"""Turns text into vectors with a small multilingual model that runs on the CPU."""

from __future__ import annotations

import os
from collections.abc import Sequence
from pathlib import Path

import numpy as np
from tokenizers import Tokenizer

# The published packages report usage to Microsoft. It is read once, when the library is loaded.
os.environ["ORT_DISABLE_TELEMETRY"] = "1"
import onnxruntime  # noqa: E402

WINDOW = 512  # tokens the model reads. The rest would be ignored.


def load(folder: Path, threads: int) -> tuple[Tokenizer, onnxruntime.InferenceSession]:
    tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
    tokenizer.no_padding()
    tokenizer.no_truncation()
    # Words such as "</s>" in a document are read as text, not as commands to the model.
    tokenizer.encode_special_tokens = True
    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = min(threads, os.cpu_count() or 1)
    options.enable_cpu_mem_arena = False  # memory goes back after a long document
    session = onnxruntime.InferenceSession(
        str(folder / "model.onnx"), options, providers=["CPUExecutionProvider"]
    )
    return tokenizer, session


def pad(rows: list[list[int]]) -> tuple[np.ndarray, np.ndarray]:
    """Rows of tokens as one table, and which of its cells are real."""
    width = max(len(row) for row in rows)
    ids = np.ones((len(rows), width), dtype=np.int64)  # 1 is the padding token
    mask = np.zeros_like(ids)
    for i, row in enumerate(rows):
        ids[i, : len(row)], mask[i, : len(row)] = row, 1
    return ids, mask


class LocalEmbedder:
    """multilingual-e5-small. It was trained with a different prefix for each side of a search."""

    model = "multilingual-e5-small"
    dimensions = 384

    def __init__(self, folder: Path, threads: int = 2) -> None:
        self.tokenizer, self.session = load(folder, threads)
        self.inputs = {item.name for item in self.session.get_inputs()}

    def token_starts(self, text: str) -> list[int]:
        encoding = self.tokenizer.encode(text, add_special_tokens=False)
        return [start for start, end in encoding.offsets if end > start]

    def passages(self, texts: Sequence[str]) -> np.ndarray:
        return self._embed([f"passage: {text}" for text in texts])

    def query(self, text: str) -> np.ndarray:
        return self._embed([f"query: {text}"])[0]

    def _embed(self, texts: list[str], batch: int = 16) -> np.ndarray:
        encodings = self.tokenizer.encode_batch(texts)
        rows = [self._cut(encoding.ids) for encoding in encodings]
        # Similar lengths together, so little time is spent on padding.
        order = sorted(range(len(rows)), key=lambda i: len(rows[i]))
        vectors = np.zeros((len(rows), self.dimensions), dtype=np.float32)
        for start in range(0, len(order), batch):
            chosen = order[start : start + batch]
            vectors[chosen] = self._run([rows[i] for i in chosen])
        return vectors

    @staticmethod
    def _cut(ids: list[int]) -> list[int]:
        return ids if len(ids) <= WINDOW else [*ids[: WINDOW - 1], ids[-1]]

    def _run(self, rows: list[list[int]]) -> np.ndarray:
        ids, mask = pad(rows)
        feed = {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)}
        hidden = self.session.run(None, {k: v for k, v in feed.items() if k in self.inputs})[0]
        weights = mask[..., None].astype(np.float32)
        return normalize((hidden * weights).sum(axis=1) / weights.sum(axis=1))


def normalize(vectors: np.ndarray) -> np.ndarray:
    lengths = np.linalg.norm(vectors, axis=-1, keepdims=True)
    return vectors / np.where(lengths == 0, 1, lengths)
