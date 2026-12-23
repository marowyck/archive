from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from archive_engine.fusion import fuse

MODEL = Path(os.environ.get("ARCHIVE_MODELS", Path(__file__).parents[3] / "models"))
MODEL /= "multilingual-e5-small"


def test_fusion_prefers_what_both_rankings_found():
    fused = fuse({"semantic": ["a", "b", "c"], "keyword": ["c", "d"]})
    assert [item for item, _ in fused] == ["c", "a", "b", "d"]
    assert fused[0][1] == pytest.approx(1 / 63 + 1 / 61)


def test_fusion_uses_weights_and_accepts_empty_rankings():
    assert fuse({"semantic": ["a"], "keyword": ["b"]}, {"keyword": 2})[0][0] == "b"
    assert fuse({"semantic": [], "keyword": []}) == []


@pytest.fixture(scope="module")
def embedder():
    if not MODEL.exists():
        pytest.skip("Run scripts/models.sh to download the model")
    from archive_engine.embed import LocalEmbedder

    return LocalEmbedder(MODEL)


def test_meaning_is_found_across_languages(embedder):
    passages = [
        "The battery bank stores energy from the solar panels.",
        "Puffins nest in burrows on the north cliff.",
        "The tower was built from granite blocks.",
    ]
    vectors = embedder.passages(passages)
    assert vectors.shape == (3, 384)
    assert np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-5)
    for question, expected in [
        ("How is electricity stored?", 0),
        ("Onde as aves fazem ninho?", 1),
        ("Which stone are the walls made of?", 2),
    ]:
        assert int(np.argmax(vectors @ embedder.query(question))) == expected


def test_the_order_and_the_batch_do_not_change_a_vector(embedder):
    texts = ["short", "a much longer text about lighthouses " * 20, "middle sized text here"]
    together = embedder.passages(texts)
    for i, text in enumerate(texts):
        assert together[i] @ embedder.passages([text])[0] > 0.98


def test_very_long_text_does_not_fail(embedder):
    assert embedder.passages(["word " * 3000]).shape == (1, 384)


def test_token_positions_match_the_text(embedder):
    text = "The lamp, café."
    starts = embedder.token_starts(text)
    assert starts == sorted(starts) and starts[0] == 0 and max(starts) < len(text)


def test_nothing_is_reported_to_the_maker_of_the_library():
    """Checked in a new process, with the variable absent at the start."""
    code = "import os, archive_engine.embed; print(os.environ['ORT_DISABLE_TELEMETRY'])"
    env = {k: v for k, v in os.environ.items() if k != "ORT_DISABLE_TELEMETRY"}
    result = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True)
    assert result.stdout.strip() == "1" and "telemetry" not in result.stderr
