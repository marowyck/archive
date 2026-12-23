"""From words with positions to headings and paragraphs in reading order."""

from __future__ import annotations

import re
import statistics
from collections import Counter
from dataclasses import dataclass, field

from .blocks import Block, Line
from .normalize import flat, join_lines
from .ocr import Word

_BULLET = re.compile(r"^(?:[•◦▪‣●○∙·–—*-]|\(?(?:\d{1,3}|[a-zA-Z]|[ivxIVX]{1,5})[.)])\s+\S")
_NUMBERED_HEADING = re.compile(r"^(?:\d+(?:\.\d+)*\.?|[IVX]+\.|chapter \w+|note [a-z]\b)\s*", re.I)


@dataclass(slots=True)
class TextLine:
    text: str
    page: int
    x0: float
    top: float
    x1: float
    bottom: float
    size: float
    bold: bool


@dataclass(slots=True)
class Page:
    number: int
    width: float
    height: float
    words: list[Word]
    tables: list[tuple[tuple[float, float, float, float], list[list[str]]]] = field(
        default_factory=list
    )
    scanned: bool = False


def assemble(pages: list[Page]) -> tuple[list[Block], list[str]]:
    lines = {page.number: _lines(page) for page in pages}
    running = _running_lines(pages, lines)
    sizes = Counter[float]()
    for page in pages:
        for line in lines[page.number]:
            sizes[round(line.size, 1)] += len(line.text)
    body = sizes.most_common(1)[0][0] if sizes else 10.0
    larger = sorted({s for s in sizes if s >= body * 1.12}, reverse=True)
    levels = {size: min(i + 1, 4) for i, size in enumerate(_merge_close(larger))}

    spacing = _spacing([lines[page.number] for page in pages if not page.scanned])
    blocks: list[Block] = []
    for page in pages:
        usual = _spacing([lines[page.number]]) if page.scanned else spacing
        kept = [line for line in lines[page.number] if _key(line, page) not in running]
        for item in _reading_order(kept, page):
            if isinstance(item, list):
                blocks += _paragraphs(item, page, body, levels, usual)
            else:
                blocks.append(_table(item, page))
    warnings = []
    if running:
        warnings.append("Text repeated at the top or bottom of pages was left out.")
    return _join_across_pages(blocks), warnings


def _merge_close(sizes: list[float]) -> list[float]:
    kept: list[float] = []
    for size in sizes:
        if not kept or kept[-1] - size > 0.6:
            kept.append(size)
    return kept


def _lines(page: Page) -> list[TextLine]:
    """Words on the same baseline, split where a wide gap separates two columns."""
    words = [w for w in page.words if not any(_inside(w, box) for box, _ in page.tables)]
    rows: list[list[Word]] = []
    for word in sorted(words, key=lambda w: ((w.top + w.bottom) / 2, w.x0)):
        middle = (word.top + word.bottom) / 2
        row = rows[-1] if rows else None
        if row and abs((row[-1].top + row[-1].bottom) / 2 - middle) < 0.45 * max(
            min(word.size, row[-1].size), 1
        ):
            row.append(word)
        else:
            rows.append([word])
    lines = []
    for row in rows:
        row.sort(key=lambda w: w.x0)
        part: list[Word] = []
        for word in row:
            if part and word.x0 - part[-1].x1 > 1.6 * max(word.size, part[-1].size):
                lines.append(_line(part, page.number))
                part = []
            part.append(word)
        lines.append(_line(part, page.number))
    return [line for line in lines if line.text]


def _line(words: list[Word], page: int) -> TextLine:
    size = statistics.median(w.size for w in words)
    return TextLine(
        flat(" ".join(w.text for w in words)), page,
        min(w.x0 for w in words), min(w.top for w in words),
        max(w.x1 for w in words), max(w.bottom for w in words),
        size, sum(w.bold for w in words) * 2 > len(words),
    )  # fmt: skip


def _inside(word: Word, box: tuple[float, float, float, float]) -> bool:
    x, y = (word.x0 + word.x1) / 2, (word.top + word.bottom) / 2
    return box[0] <= x <= box[2] and box[1] <= y <= box[3]


def _key(line: TextLine, page: Page) -> str:
    edge = "top" if line.top < page.height * 0.09 else ""
    if line.bottom > page.height * 0.91:
        edge = "bottom"
    return f"{edge}:{re.sub(r'[0-9]+', '#', line.text)}" if edge else ""


def _running_lines(pages: list[Page], lines: dict[int, list[TextLine]]) -> set[str]:
    """Headers, footers and page numbers: the same text at the edge of most pages."""
    if len(pages) < 4:
        return set()
    seen = Counter[str]()
    for page in pages:
        seen.update({_key(line, page) for line in lines[page.number]} - {""})
    # Left and right pages often have different headers, so a third is enough.
    return {key for key, count in seen.items() if count >= max(3, len(pages) * 0.3)}


def _spacing(pages: list[list[TextLine]]) -> float:
    """The usual gap between two lines of the same paragraph, as a share of the letter size."""
    gaps = [
        (below.top - above.bottom) / above.size
        for lines in pages
        for above, below in zip(lines, lines[1:], strict=False)
        if above.size and abs(above.x0 - below.x0) < above.size and below.top > above.top
    ]
    return max(0.0, statistics.quantiles(gaps, n=3)[0]) if len(gaps) > 1 else 0.2


def _reading_order(lines: list[TextLine], page: Page):
    """Groups of lines, and tables, in the order a person reads them."""
    gutter = _gutter(lines, page)
    left: list[TextLine] = []
    right: list[TextLine] = []
    tables = sorted(page.tables, key=lambda t: t[0][1])

    def flush():
        for column in (left, right):
            if column:
                yield list(column)
                column.clear()

    for line in sorted(lines, key=lambda item: (item.top, item.x0)):
        while tables and tables[0][0][1] < line.top:
            yield from flush()
            yield tables.pop(0)
        if gutter is None or line.x1 <= gutter:
            left.append(line)
        elif line.x0 >= gutter:
            right.append(line)
        else:  # crosses the gutter, so what is above it has been read
            yield from flush()
            yield [line]
    yield from flush()
    yield from tables


def _gutter(lines: list[TextLine], page: Page) -> float | None:
    """The middle of the empty strip between two columns, if there are two."""
    if len(lines) < 12:
        return None
    best, best_count = None, 0
    for step in range(35, 66):
        x = page.width * step / 100
        crossing = sum(1 for line in lines if line.x0 < x < line.x1)
        before = sum(1 for line in lines if line.x1 <= x)
        after = sum(1 for line in lines if line.x0 >= x)
        balanced = min(before, after)
        if balanced > best_count and crossing < 0.25 * len(lines) and balanced > 0.2 * len(lines):
            best, best_count = x, balanced
    return best


def _paragraphs(
    lines: list[TextLine], page: Page, body: float, levels: dict[float, int], usual: float
) -> list[Block]:
    left = min(line.x0 for line in lines)
    right = max(line.x1 for line in lines)
    blocks: list[Block] = []
    group: list[TextLine] = []
    group_level = 0

    def close() -> None:
        if group:
            blocks.append(_block(group, page, group_level))
            group.clear()

    for i, line in enumerate(lines):
        level = _heading_level(line, body, levels, page.scanned, right - left)
        if group:
            previous = lines[i - 1]
            indented = line.x0 - left > 0.8 * line.size and previous.x0 - left < 0.4 * line.size
            starts = (
                line.top - previous.bottom > (usual + 0.45) * line.size
                or level != group_level
                or (not level and (_BULLET.match(line.text) or indented))
            )
            if starts:
                close()
        group_level = level
        group.append(line)
    close()
    return blocks


def _heading_level(
    line: TextLine, body: float, levels: dict[float, int], scanned: bool, width: float
) -> int:
    if len(line.text) > 160 or not re.search(r"[^\W\d_]", line.text):
        return 0
    if scanned:  # sizes measured from an image vary with the letters in the word
        return 1 if line.size > body * 1.7 else 0
    if line.size >= body * 1.12:
        return min(levels.items(), key=lambda item: abs(item[0] - line.size))[1]
    short = line.x1 - line.x0 < 0.75 * width or _NUMBERED_HEADING.match(line.text)
    if line.bold and short and not line.text.endswith((".", ",", ";")):
        return min(len(set(levels.values())) + 1, 5)
    return 0


def _block(lines: list[TextLine], page: Page, level: int) -> Block:
    text, spans = join_lines([line.text for line in lines])
    kind = "heading" if level else "list_item" if _BULLET.match(text) else "paragraph"
    places = [
        Line(start, end, page.number, _relative((ln.x0, ln.top, ln.x1, ln.bottom), page))
        for ln, (start, end) in zip(lines, spans, strict=True)
    ]
    return Block(kind, text, level, page.number, lines=places)


def _table(item, page: Page) -> Block:
    from .blocks import table_text

    box, rows = item
    text = table_text(rows)
    line = Line(0, len(text), page.number, _relative(box, page))
    return Block("table", text, page=page.number, rows=rows, lines=[line])


def _relative(box, page: Page) -> tuple[float, float, float, float]:
    x0, top, x1, bottom = box
    values = (x0 / page.width, top / page.height, x1 / page.width, bottom / page.height)
    return tuple(round(min(max(v, 0), 1), 4) for v in values)  # type: ignore[return-value]


def _join_across_pages(blocks: list[Block]) -> list[Block]:
    """A paragraph that stops in the middle of a sentence continues on the next page or column."""
    joined: list[Block] = []
    for block in blocks:
        previous = joined[-1] if joined else None
        if (
            previous
            and previous.kind in ("paragraph", "list_item")
            and block.kind == "paragraph"
            and block.text[0].islower()
            and previous.text[-1] not in ".!?:;"
        ):
            text, spans = join_lines([previous.text, block.text])
            shift = spans[1][0]
            limit = spans[0][1]
            for line in previous.lines:
                line.end = min(line.end, limit)
            for line in block.lines:
                line.start += shift
                line.end += shift
            previous.text = text
            previous.lines += block.lines
        else:
            joined.append(block)
    return joined
