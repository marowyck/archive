"""Reads the question and a passage together, which is slower and finer than comparing vectors."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import numpy as np

from .embed import WINDOW, load, pad


class LocalReranker:
    """A small multilingual cross-encoder, trained on translations of MS MARCO."""

    model = "mmarco-mMiniLMv2-L12-H384-v1"

    def __init__(self, folder: Path, threads: int = 2) -> None:
        self.tokenizer, self.session = load(folder, threads)
        self.inputs = {item.name for item in self.session.get_inputs()}

    def scores(self, question: str, passages: Sequence[str], batch: int = 8) -> list[float]:
        """Between 0 and 1 for each passage. Only their order means something."""
        encodings = self.tokenizer.encode_batch([(question[:1000], text) for text in passages])
        rows = [e.ids if len(e.ids) <= WINDOW else [*e.ids[: WINDOW - 1], e.ids[-1]] for e in encodings]  # fmt: skip
        order = sorted(range(len(rows)), key=lambda i: len(rows[i]))
        scores = [0.0] * len(rows)
        for start in range(0, len(order), batch):
            chosen = order[start : start + batch]
            ids, mask = pad([rows[i] for i in chosen])
            feed = {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)}
            values = self.session.run(None, {k: v for k, v in feed.items() if k in self.inputs})[0]
            for i, value in zip(chosen, values.reshape(-1), strict=True):
                scores[i] = float(1 / (1 + np.exp(-value)))
        return scores
