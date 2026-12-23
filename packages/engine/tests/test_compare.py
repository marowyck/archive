from __future__ import annotations

from archive_engine.blocks import Block
from archive_engine.compare import compare


def blocks(*texts, kind="paragraph"):
    return [Block(kind=kind, text=text) for text in texts]


def kinds(before, after):
    return [change.kind for change in compare(before, after)]


def test_the_same_document_has_no_changes():
    assert kinds(blocks("One.", "Two."), blocks("One.", "Two  .")[:1] + blocks("Two.")) == [
        "same",
        "same",
    ]


def test_a_new_line_break_is_not_a_change():
    assert kinds(blocks("One two three."), blocks("One two\nthree.")) == ["same"]


def test_the_words_that_changed():
    [change] = compare(
        blocks("The colony has 1,610 pairs of petrels."),
        blocks("The colony has 1,240 pairs of petrels."),
    )
    assert change.kind == "changed"
    assert "".join(t for k, t in change.parts if k != "removed") == change.after.text
    assert "".join(t for k, t in change.parts if k != "added") == change.before.text
    assert ("removed", "1,610") in change.parts and ("added", "1,240") in change.parts


def test_blocks_added_and_removed():
    before = blocks("Alpha beta gamma.", "Old words here entirely.", "The end.")
    after = blocks("Alpha beta gamma.", "The end.", "Something appended afterwards.")
    assert kinds(before, after) == ["same", "removed", "same", "added"]


def test_unlike_blocks_are_not_a_change_of_each_other():
    assert kinds(blocks("Cats sleep often."), blocks("Prices rose in March 1887.")) == [
        "added",
        "removed",
    ]


def test_a_heading_does_not_become_a_paragraph():
    found = kinds(blocks("Same words", kind="heading"), blocks("Same words here"))
    assert found == ["added", "removed"]


def test_long_documents_are_compared_quickly():
    before = blocks(*(f"Paragraph {i} about subject {i % 7} and more words." for i in range(2000)))
    after = [*before[:900], *blocks("Inserted sentence in the middle."), *before[950:]]
    found = kinds(before, after)
    assert found.count("removed") == 50 and found.count("added") == 1
