"""Word and PowerPoint."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from ..blocks import Block, Document, table_text
from ..normalize import clean, flat
from ..ocr import Ocr


def _properties(core: Any) -> dict[str, str]:
    values = {
        "title": flat(core.title or ""),
        "author": flat(core.author or ""),
        "subject": flat(core.subject or ""),
        "created": core.created.date().isoformat() if core.created else "",
    }
    # The library's own template leaves this name when nobody wrote one.
    return {
        k: v for k, v in values.items() if v and v not in ("python-docx", "PowerPoint Presentation")
    }


def docx(path: Path, _: Ocr | None) -> Document:
    """A Word file has no pages until something lays it out, so none are reported."""
    from docx import Document as open_docx
    from docx.table import Table

    source = open_docx(str(path))
    blocks: list[Block] = []
    counters: dict[tuple[int, int], int] = {}
    for item in source.iter_inner_content():
        if isinstance(item, Table):
            blocks.append(_docx_table(item))
            continue
        content = flat(item.text)
        style = (item.style.name or "") if item.style else ""
        heading = re.fullmatch(r"(?:Heading|Título) (\d)", style)
        numbering = item._p.pPr.numPr if item._p.pPr is not None else None
        if style == "Title":
            blocks.append(Block("heading", content, 1))
        elif heading:
            blocks.append(Block("heading", content, int(heading[1])))
        elif style.startswith("List Number"):
            key = (-1, 0)
            counters[key] = counters.get(key, 0) + 1
            blocks.append(Block("list_item", f"{counters[key]}. {content}" if content else ""))
        elif style.startswith("List") or numbering is not None:
            blocks.append(Block("list_item", f"- {content}" if content else ""))
        elif "Quote" in style:
            blocks.append(Block("quote", content))
        else:
            blocks.append(Block("paragraph", content))
        if not style.startswith("List Number") and content:
            counters.clear()
    return Document(blocks, _properties(source.core_properties))


def _docx_table(table: Any) -> Block:
    rows = []
    for row in table.rows:
        cells, last = [], None
        for cell in row.cells:  # a merged cell is repeated once per column
            cells.append("" if cell._tc is last else flat(cell.text))
            last = cell._tc
        if any(cells):
            rows.append(cells)
    return Block("table", table_text(rows), rows=rows)


def pptx(path: Path, _: Ocr | None) -> Document:
    from pptx import Presentation

    source = Presentation(str(path))
    blocks: list[Block] = []
    for number, slide in enumerate(source.slides, 1):
        title = slide.shapes.title
        name = flat(title.text_frame.text) if title is not None else ""
        blocks.append(Block("heading", name or f"Slide {number}", 1, number))
        for shape in sorted(_shapes(slide.shapes), key=lambda s: (s.top or 0, s.left or 0)):
            if title is not None and shape.shape_id == title.shape_id:
                continue
            if shape.has_text_frame:
                blocks += _bullets(shape.text_frame, number)
            elif getattr(shape, "has_table", False) and shape.has_table:
                rows = [[flat(c.text) for c in row.cells] for row in shape.table.rows]
                blocks.append(Block("table", table_text(rows), page=number, rows=rows))
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            notes = clean(slide.notes_slide.notes_text_frame.text).strip()
            if notes:
                blocks.append(Block("paragraph", notes, page=number, location="speaker notes"))
    return Document(blocks, _properties(source.core_properties), len(source.slides))


def _shapes(shapes: Any):
    for shape in shapes:
        if shape.shape_type == 6:  # a group
            yield from _shapes(shape.shapes)
        else:
            yield shape


def _bullets(frame: Any, page: int) -> list[Block]:
    lines = [flat(p.text) for p in frame.paragraphs if flat(p.text)]
    if len(lines) == 1:
        return [Block("paragraph", lines[0], page=page)]
    return [Block("list_item", f"- {line}", page=page) for line in lines]
