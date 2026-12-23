"""The common shape every document is turned into."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

SEPARATOR = "\n\n"
KINDS = ("heading", "paragraph", "list_item", "table", "code", "quote", "reference")


@dataclass(slots=True)
class Line:
    """Where part of a block sits on a page. Offsets are inside the block, boxes from 0 to 1."""

    start: int
    end: int
    page: int
    box: tuple[float, float, float, float]


@dataclass(slots=True)
class Block:
    kind: str
    text: str
    level: int = 0  # of a heading, from 1
    page: int | None = None  # a page or a slide, and only when the format really has them
    location: str = ""  # "Sheet1!A2:D31" or "rows 1-30", for formats without pages
    section: list[str] = field(default_factory=list)  # headings above this block
    rows: list[list[str]] | None = None  # of a table, with its header first
    lines: list[Line] = field(default_factory=list)
    start: int = 0  # offsets in the text of the whole document
    end: int = 0


@dataclass(slots=True)
class Document:
    blocks: list[Block]
    metadata: dict[str, Any] = field(default_factory=dict)
    pages: int | None = None
    warnings: list[str] = field(default_factory=list)
    timings: dict[str, int] = field(default_factory=dict)  # milliseconds
    ocr_pages: list[int] = field(default_factory=list)

    @property
    def text(self) -> str:
        return SEPARATOR.join(block.text for block in self.blocks)

    def to_json(self) -> dict[str, Any]:
        return asdict(self) | {"text": self.text}


def finish(document: Document) -> Document:
    """Drop empty blocks, then work out sections and offsets."""
    document.blocks = [block for block in document.blocks if block.text.strip()]
    trail: list[tuple[int, str]] = []
    position = 0
    for block in document.blocks:
        if block.kind == "heading":
            trail = [entry for entry in trail if entry[0] < block.level]
        block.section = [title for _, title in trail]
        if block.kind == "heading":
            trail.append((block.level, block.text))
        block.start, block.end = position, position + len(block.text)
        position = block.end + len(SEPARATOR)
    _mark_references(document.blocks)
    return document


_REFERENCE_TITLES = {
    "references", "bibliography", "works cited", "literature cited",
    "referências", "referências bibliográficas", "bibliografia", "referencias",
}  # fmt: skip


def _mark_references(blocks: list[Block]) -> None:
    for block in blocks:
        if block.kind in ("paragraph", "list_item") and any(
            title.strip(" .:0123456789").lower() in _REFERENCE_TITLES for title in block.section
        ):
            block.kind = "reference"


def table_text(rows: list[list[str]]) -> str:
    """One line per row. Cells keep their column with a separator that survives search."""
    return "\n".join(" | ".join(cell for cell in row) for row in rows)
