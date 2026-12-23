from __future__ import annotations

import os
from pathlib import Path

import pytest

from archive_engine.rerank import LocalReranker

MODELS = Path(os.environ.get("ARCHIVE_MODELS", Path(__file__).parents[3] / "models"))
FOLDER = MODELS / LocalReranker.model
pytestmark = pytest.mark.skipif(not FOLDER.exists(), reason="The model was not downloaded")


@pytest.fixture(scope="module")
def reranker():
    return LocalReranker(FOLDER)


PASSAGES = [
    "Storm petrels nest on the northern cliffs of the rock.",
    "The battery bank has a voltage of 48 volts.",
    "The lamp was lit for the first time on 14 March 1887.",
]


def test_the_passage_that_answers_is_first(reranker):
    scores = reranker.scores("When was the lamp first lit?", PASSAGES)
    assert len(scores) == 3 and max(scores) == scores[2] > 0.5
    assert all(0 <= score <= 1 for score in scores)


def test_the_order_and_the_batch_do_not_matter(reranker):
    question = "What is the voltage of the batteries?"
    together = reranker.scores(question, PASSAGES)
    one_by_one = [reranker.scores(question, [passage])[0] for passage in PASSAGES]
    assert together == pytest.approx(one_by_one, abs=0.05)


def test_nothing_to_score(reranker):
    assert list(reranker.scores("anything", [])) == []
