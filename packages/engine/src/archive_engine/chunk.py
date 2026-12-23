"""Splits a document into passages.

A passage is always an exact slice of the document text, so anything quoted from it can be found
again. What it needs to be understood alone, such as the header of a table, goes in `context`.
"""

from __future__ import annotations

import re
from bisect import bisect_left
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from .blocks import Block

STRATEGIES = ("structural", "recursive", "semantic", "fixed")
Span = tuple[int, int]
Embed = Callable[[Sequence[str]], np.ndarray]  # one vector of length 1 for each text


@dataclass(frozen=True, slots=True)
class Options:
    strategy: str = "structural"
    size: int = 320  # tokens
    overlap: int = 40

    def __post_init__(self) -> None:
        if self.strategy not in STRATEGIES:
            raise ValueError(f"Unknown strategy: {self.strategy}")
        if not 32 <= self.size <= 2000 or not 0 <= self.overlap <= self.size // 2:
            raise ValueError("The overlap can be at most half of the size")


@dataclass(slots=True)
class Chunk:
    text: str
    start: int
    end: int
    tokens: int
    kind: str  # text, table or reference
    section: list[str] = field(default_factory=list)
    context: str = ""  # header of a table that was split
    page: int | None = None
    last_page: int | None = None
    location: str = ""


def token_starts(text: str) -> list[int]:
    """A rough tokenizer for when the real one is not available: words of up to 6 letters."""
    return [
        start
        for match in re.finditer(r"\w+|[^\w\s]", text)
        for start in range(match.start(), match.end(), 6)
    ]


def chunk(
    text: str,
    blocks: list[Block],
    options: Options | None = None,
    starts: list[int] | None = None,
    embed: Embed | None = None,
) -> list[Chunk]:
    """`starts` is where each token begins. `embed` is needed by the semantic strategy."""
    options = options or Options()
    splitter = _Splitter(text, token_starts(text) if starts is None else starts, options)
    chunks: list[Chunk] = []
    for group in _groups(blocks, options.strategy):
        if group[0].kind == "table":
            chunks += splitter.table(group[0])
            continue
        spans = splitter.spans(group, embed)
        chunks += [splitter.build(span, group) for span in spans]
    return chunks


def _groups(blocks: list[Block], strategy: str) -> list[list[Block]]:
    """Runs of blocks that may share a passage. A table is always alone, so it is never cut."""
    by_section = strategy in ("structural", "semantic")
    groups: list[list[Block]] = []
    for block in blocks:
        previous = groups[-1][-1] if groups else None
        starts_new = (
            previous is None
            or block.kind == "table"
            or previous.kind == "table"
            or (block.kind == "reference") != (previous.kind == "reference")
            or (by_section and block.kind == "heading" and previous.kind != "heading")
            # A slide or a sheet is its own unit. A page is not: text flows across pages.
            or (by_section and block.location != previous.location)
        )
        if starts_new:
            groups.append([block])
        else:
            groups[-1].append(block)
    # Headings alone say nothing that the section of the next passage does not already say.
    useful = [g for g in groups if any(block.kind != "heading" for block in g)]
    return useful or groups


class _Splitter:
    def __init__(self, text: str, starts: list[int], options: Options) -> None:
        self.text, self.starts, self.options = text, starts, options

    def count(self, span: Span) -> int:
        return bisect_left(self.starts, span[1]) - bisect_left(self.starts, span[0])

    def spans(self, group: list[Block], embed: Embed | None) -> list[Span]:
        whole = (group[0].start, group[-1].end)
        if self.options.strategy == "fixed":
            return self.pack(self.words(whole))
        if self.options.strategy == "semantic":
            if embed is None:
                raise ValueError("The semantic strategy needs an embedding function")
            return self.by_meaning(group, embed)
        if self.count(whole) <= self.options.size:
            return [whole]
        return self.pack([piece for b in group for piece in self.pieces((b.start, b.end))])

    # --- splitting -------------------------------------------------------------------------

    def split(self, span: Span, pattern: str) -> list[Span]:
        """Cut after each match, leaving no spaces at the edges."""
        cuts = [span[0]] + [
            m.end() for m in re.compile(pattern).finditer(self.text, span[0], span[1])
        ]
        pairs = zip(cuts, [*cuts[1:], span[1]], strict=True)
        return [trimmed for pair in pairs if (trimmed := self.trim(pair))]

    def trim(self, span: Span) -> Span | None:
        part = self.text[span[0] : span[1]]
        start = span[0] + len(part) - len(part.lstrip())
        end = span[1] - (len(part) - len(part.rstrip()))
        return (start, end) if end > start else None

    def sentences(self, span: Span) -> list[Span]:
        return self.split(span, r"\n|(?<=[.!?…。！？])[\"”’)\]]*(?:\s+|$)")

    def words(self, span: Span) -> list[Span]:
        words = []
        for start, end in self.split(span, r"\s+"):
            # Text without spaces, such as Chinese or a long address, is cut by tokens.
            while self.count((start, end)) > self.options.size:
                cut = self.starts[bisect_left(self.starts, start) + self.options.size]
                words.append((start, cut))
                start = cut
            words.append((start, end))
        return words

    def pieces(self, span: Span) -> list[Span]:
        """The largest natural parts that fit: a paragraph, then lines, sentences and words."""
        if self.count(span) <= self.options.size:
            return [span]
        for parts in (self.split(span, r"\n"), self.sentences(span)):
            if len(parts) > 1:
                return [piece for part in parts for piece in self.pieces(part)]
        return self.pack(self.words(span), overlap=0)

    def pack(self, parts: list[Span], overlap: int | None = None) -> list[Span]:
        """Join neighbours while they fit. Each result begins with the end of the last one."""
        overlap = self.options.overlap if overlap is None else overlap
        packed: list[Span] = []
        first = 0
        while first < len(parts):
            last = first
            while (
                last + 1 < len(parts)
                and self.count((parts[first][0], parts[last + 1][1])) <= self.options.size
            ):
                last += 1
            packed.append((parts[first][0], parts[last][1]))
            if last + 1 >= len(parts):
                break
            following = last + 1
            while (
                following - 1 > first
                and self.count((parts[following - 1][0], parts[last][1])) <= overlap
            ):
                following -= 1
            first = following
        return packed

    # --- by meaning ------------------------------------------------------------------------

    def by_meaning(self, group: list[Block], embed: Embed) -> list[Span]:
        """Cut where neighbouring sentences are least alike, compared with the rest of the text."""
        sentences = [s for b in group for s in self.sentences((b.start, b.end))]
        sentences = [piece for s in sentences for piece in self.pieces(s)]
        if len(sentences) < 3:
            return self.pack(sentences, overlap=0)
        # Two sentences on each side, because one alone is often too short to have a subject.
        pairs = zip(sentences, [*sentences[1:], sentences[-1]], strict=True)
        vectors = embed([self.text[left[0] : right[1]] for left, right in pairs])
        last = len(sentences) - 1
        scores = [float(vectors[max(0, i - 1)] @ vectors[i + 1]) for i in range(last)]
        drop = float(np.mean(scores) - np.std(scores))

        def cut(first: int, last: int) -> list[Span]:
            """The deepest drop first, so a small one nearby cannot take its place."""
            whole = (sentences[first][0], sentences[last][1])
            if first == last:
                return [whole]
            full = self.count(whole) > self.options.size
            smallest = self.options.size // 5
            places = [
                i
                for i in range(first, last)
                if self.count((whole[0], sentences[i][1])) >= smallest
                and self.count((sentences[i + 1][0], whole[1])) >= smallest
            ]
            best = min(places or range(first, last), key=lambda i: scores[i])
            if not full and (not places or scores[best] >= drop):
                return [whole]
            return cut(first, best) + cut(best + 1, last)

        return cut(0, last)

    # --- building --------------------------------------------------------------------------

    def table(self, block: Block) -> list[Chunk]:
        """Whole when it fits. Otherwise by rows, and each part carries the header."""
        whole = (block.start, block.end)
        if self.count(whole) <= self.options.size:
            return [self.build(whole, [block])]
        lines = self.split(whole, r"\n")
        header = self.text[lines[0][0] : lines[0][1]]
        room = max(16, self.options.size - self.count(lines[0]))
        chunks: list[Chunk] = []
        rows = [piece for line in lines for piece in self.pieces(line)]
        first = 0
        for i in range(1, len(rows) + 1):
            if i == len(rows) or self.count((rows[first][0], rows[i][1])) > room:
                part = self.build((rows[first][0], rows[i - 1][1]), [block])
                part.context = header if first else ""
                chunks.append(part)
                first = i
        return chunks

    def build(self, span: Span, group: list[Block]) -> Chunk:
        inside = [b for b in group if b.start < span[1] and b.end > span[0]]
        pages = _pages(inside, span)
        locations = list(dict.fromkeys(b.location for b in inside if b.location))
        content = next((b for b in inside if b.kind != "heading"), inside[-1])
        kind = content.kind if content.kind in ("table", "reference") else "text"
        return Chunk(
            text=self.text[span[0] : span[1]],
            start=span[0],
            end=span[1],
            tokens=self.count(span),
            kind=kind,
            section=content.section,
            page=pages[0] if pages else None,
            last_page=pages[-1] if pages else None,
            location=locations[0] if len(locations) == 1 else "",
        )


def _pages(blocks: list[Block], span: Span) -> list[int]:
    """From the position of each line when there is one, because a block can cross pages."""
    pages: set[int] = set()
    for block in blocks:
        lines: list[Any] = [
            line
            for line in block.lines
            if block.start + line.start < span[1] and block.start + line.end > span[0]
        ]
        if lines:
            pages.update(line.page for line in lines)
        elif block.page is not None:
            pages.add(block.page)
    return sorted(pages)
