"""Plain text, Markdown and HTML."""

from __future__ import annotations

import re
from pathlib import Path

from ..blocks import Block, Document, table_text
from ..normalize import clean, flat
from ..ocr import Ocr

_IGNORED = [
    "script", "style", "noscript", "template", "svg", "iframe", "form", "button", "nav",
    "footer", "aside", "dialog", "head",
]  # fmt: skip
_HIDDEN = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden|font-size\s*:\s*0(?!\.)", re.I)
_CONTAINERS = {"p", "h1", "h2", "h3", "h4", "h5", "h6", "li", "table", "pre", "blockquote"}


def decode(content: bytes) -> str:
    from charset_normalizer import from_bytes

    for encoding in (
        ("utf-8-sig", "utf-16") if content[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig",)
    ):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    best = from_bytes(content).best()
    return str(best) if best else content.decode("latin-1")


def text(path: Path, _: Ocr | None) -> Document:
    source = clean(decode(path.read_bytes()))
    blocks = [Block("paragraph", _reflow(part)) for part in re.split(r"\n\s*\n", source)]
    return Document(blocks)


def _reflow(paragraph: str) -> str:
    """Undo hard wrapping, but leave verses, lists and aligned text alone."""
    lines = paragraph.strip("\n").split("\n")
    wrapped = len(lines) > 1 and all(45 <= len(line) <= 100 for line in lines[:-1])
    return flat(paragraph) if wrapped or len(lines) == 1 else paragraph.strip()


def markdown(path: Path, _: Ocr | None) -> Document:
    from markdown_it import MarkdownIt

    source = clean(decode(path.read_bytes()))
    front, metadata = re.match(r"\A---\n(.*?)\n---\n", source, re.S), {}
    if front:
        source = source[front.end() :]
        for line in front[1].split("\n"):
            key, _, value = line.partition(":")
            if key.strip() in ("title", "author", "date") and value.strip():
                name = "created" if key.strip() == "date" else key.strip()
                metadata[name] = value.strip().strip("\"'")
    rendered = MarkdownIt("commonmark", {"html": False}).enable("table").render(source)
    document = parse_html(rendered, whole=True)
    document.metadata = metadata
    return document


def html(path: Path, _: Ocr | None) -> Document:
    return parse_html(decode(path.read_bytes()))


def parse_html(source: str, whole: bool = False) -> Document:
    from bs4 import BeautifulSoup, Comment

    soup = BeautifulSoup(source, "lxml")
    metadata = _html_metadata(soup)
    for tag in soup.find_all(_IGNORED):
        tag.decompose()
    for tag in soup.find_all(attrs={"hidden": True}) + soup.find_all(attrs={"aria-hidden": "true"}):
        tag.decompose()
    for tag in soup.find_all(style=_HIDDEN):
        if not tag.decomposed:
            tag.decompose()
    for comment in soup.find_all(string=lambda s: isinstance(s, Comment)):
        comment.extract()
    root = soup.body or soup
    if not whole:
        for candidate in (soup.find("article"), soup.find("main"), soup.find(role="main")):
            # A short article element is usually a card in a list, not the page itself.
            if candidate and len(candidate.get_text()) > 0.4 * len(root.get_text()):
                root = candidate
                break
    blocks: list[Block] = []
    _walk(root, blocks)
    return Document(blocks, metadata)


def _html_metadata(soup) -> dict[str, str]:
    def meta(*names: str) -> str:
        for name in names:
            tag = soup.find("meta", attrs={"property": name}) or soup.find(
                "meta", attrs={"name": name}
            )
            if tag and tag.get("content"):
                return flat(str(tag["content"]))
        return ""

    title = meta("og:title", "citation_title") or (
        flat(soup.title.get_text()) if soup.title else ""
    )
    created = meta("article:published_time", "citation_publication_date", "date")[:10]
    values = {"title": title, "author": meta("author", "citation_author"), "created": created}
    return {name: value for name, value in values.items() if value}


def _walk(node, blocks: list[Block]) -> None:
    from bs4 import NavigableString

    loose: list[str] = []

    def flush() -> None:
        content = flat("".join(loose))
        loose.clear()
        if content:
            blocks.append(Block("paragraph", content))

    for child in node.children:
        if isinstance(child, NavigableString):
            loose.append(str(child))
            continue
        name = child.name
        if name not in _CONTAINERS and child.find(list(_CONTAINERS)) is None:
            block_level = name in (
                "div",
                "section",
                "figcaption",
                "dt",
                "dd",
                "address",
                "br",
                "hr",
            )
            if block_level:
                flush()
            loose.append(child.get_text())
            if block_level:
                flush()
            continue
        flush()
        if re.fullmatch(r"h[1-6]", name):
            blocks.append(Block("heading", flat(child.get_text()), int(name[1])))
        elif name == "p":
            blocks.append(Block("paragraph", flat(child.get_text())))
        elif name == "pre":
            blocks.append(Block("code", clean(child.get_text()).strip("\n")))
        elif name == "blockquote":
            blocks.append(Block("quote", flat(child.get_text(" "))))
        elif name == "table":
            _table(child, blocks)
        elif name == "li":
            _list_item(child, blocks)
        else:
            _walk(child, blocks)
    flush()


def _list_item(item, blocks: list[Block]) -> None:
    nested = [tag.extract() for tag in item.find_all(["ul", "ol"], recursive=False)]
    marker = "- "
    if item.parent and item.parent.name == "ol":
        start = item.parent.get("start", "1")
        first = int(start) if str(start).isdigit() else 1
        marker = f"{first + len(item.find_previous_siblings('li'))}. "
    content = flat(item.get_text(" "))
    if content:
        blocks.append(Block("list_item", marker + content))
    for tag in nested:
        _walk(tag, blocks)


def _table(table, blocks: list[Block]) -> None:
    rows = [
        [flat(cell.get_text(" ")) for cell in row.find_all(["th", "td"], recursive=False)]
        for row in table.find_all("tr")
    ]
    rows = [row for row in rows if any(row)]
    if len(rows) >= 2 and max(len(row) for row in rows) >= 2:
        blocks.append(Block("table", table_text(rows), rows=rows))
    else:  # used for layout
        blocks.extend(Block("paragraph", cell) for row in rows for cell in row if cell)
