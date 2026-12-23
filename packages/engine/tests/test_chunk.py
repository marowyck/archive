from __future__ import annotations

import zlib

import numpy as np
import pytest
from conftest import read

from archive_engine.blocks import Block, Document, finish, table_text
from archive_engine.chunk import STRATEGIES, Options, chunk, token_starts


def bag_of_words(texts) -> np.ndarray:
    """Shared words, enough to tell one subject from another."""
    vectors = np.zeros((len(texts), 512))
    for i, text in enumerate(texts):
        for word in text.lower().split():
            vectors[i, zlib.crc32(word.encode()) % 512] = 1
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


def make(*blocks: Block) -> Document:
    return finish(Document(blocks=list(blocks)))


def split(document: Document, **options):
    return chunk(document.text, document.blocks, Options(**options), embed=bag_of_words)


@pytest.mark.parametrize("strategy", STRATEGIES)
@pytest.mark.parametrize(
    "name",
    ["corvane-report.pdf", "maintenance-handbook.docx", "battery-readings.xlsx",
     "solar-briefing.pptx", "wildlife.md", "farol-pt.txt"],
)  # fmt: skip
def test_passages_are_exact_and_nothing_is_lost(strategy, name):
    document = read(name)
    chunks = split(document, strategy=strategy, size=64, overlap=8)
    covered = set()
    for c in chunks:
        assert c.text == document.text[c.start : c.end]
        assert c.text == c.text.strip()
        assert c.tokens <= 64
        covered.update(range(c.start, c.end))
    for block in document.blocks:
        if block.kind != "heading":
            inside = range(block.start, block.end)
            missing = "".join(document.text[i] for i in inside if i not in covered)
            assert not missing.strip()


@pytest.mark.parametrize("strategy", STRATEGIES)
def test_a_table_is_never_cut_when_it_fits(strategy):
    document = read("corvane-report.pdf")
    table = next(b for b in document.blocks if b.kind == "table")
    [found] = [c for c in split(document, strategy=strategy) if c.kind == "table"]
    assert (found.start, found.end) == (table.start, table.end)
    assert found.page == 3 and found.section[-1] == "5. Reliability"


def test_a_long_table_repeats_its_header_as_context():
    rows = [["Year", "Failures"], *[[str(1900 + i), str(i)] for i in range(80)]]
    document = make(Block("table", table_text(rows), rows=rows))
    chunks = split(document, size=64, overlap=0)
    assert len(chunks) > 3
    assert chunks[0].context == "" and chunks[0].text.startswith("Year | Failures")
    assert {c.context for c in chunks[1:]} == {"Year | Failures"}
    assert "\n".join(c.text for c in chunks) == document.text


def test_structural_passages_stay_in_their_section():
    chunks = split(read("corvane-report.pdf"))
    power = next(c for c in chunks if "battery bank of 48 volts" in c.text)
    assert power.section[-1] == "4. Power"
    assert "Table 1" not in power.text


def test_overlap_repeats_whole_sentences():
    sentences = [f"Sentence number {i} is about the lamp." for i in range(40)]
    document = make(Block("paragraph", " ".join(sentences)))
    chunks = split(document, strategy="recursive", size=64, overlap=16)
    for before, after in zip(chunks, chunks[1:], strict=False):
        shared = document.text[after.start : before.end]
        assert shared.startswith("Sentence") and shared.endswith(".")


def test_semantic_passages_break_where_the_subject_changes():
    lamp = " ".join(
        f"The lamp and the lens turn in the lantern room at night {i}." for i in range(8)
    )
    birds = " ".join(f"Puffins nest under grass on cliffs every spring {i}." for i in range(8))
    document = make(Block("paragraph", lamp), Block("paragraph", birds))
    chunks = split(document, strategy="semantic", size=400, overlap=0)
    assert any(c.text.startswith("Puffins") for c in chunks)
    assert not any("lamp" in c.text and "Puffins" in c.text for c in chunks)


def test_text_without_spaces_is_still_split():
    document = make(Block("paragraph", "灯台" * 600))
    chunks = split(document, strategy="fixed", size=64, overlap=0)
    assert len(chunks) > 2 and "".join(c.text for c in chunks) == document.text


def test_a_passage_across_pages_says_both():
    document = read("corvane-report.pdf")
    whole = split(document, strategy="recursive", size=2000, overlap=0)[0]
    assert whole.page == 1 and whole.last_page > 1


def test_no_page_is_invented():
    assert {c.page for c in split(read("maintenance-handbook.docx"))} == {None}


def test_references_are_marked():
    assert any(c.kind == "reference" for c in split(read("corvane-report.pdf")))


def test_options_are_checked():
    for bad in ({"strategy": "magic"}, {"size": 5}, {"size": 100, "overlap": 90}):
        with pytest.raises(ValueError):
            Options(**bad)


def test_rough_tokens_grow_with_long_words():
    assert len(token_starts("a bb")) == 2
    assert len(token_starts("incomprehensibility")) == 4
