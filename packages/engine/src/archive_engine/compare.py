"""What changed between two versions of a document, first by block and then by word."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from .blocks import Block

_WORD = re.compile(r"\s+|\d+(?:[.,:]\d+)*|\w+|[^\w\s]")
ALIKE = 0.5  # blocks less alike than this are one removed and one added
LONGEST = 4000  # characters. Comparing the words of longer blocks takes too long.


@dataclass(slots=True)
class Change:
    kind: str  # same, added, removed, changed
    before: Block | None = None
    after: Block | None = None
    # Parts of a changed block: ("same" | "added" | "removed", text)
    parts: list[tuple[str, str]] = field(default_factory=list)


def compare(before: Sequence[Block], after: Sequence[Block]) -> list[Change]:
    old, new = ([" ".join(b.text.split()) for b in side] for side in (before, after))
    changes: list[Change] = []
    matcher = SequenceMatcher(None, old, new, autojunk=False)
    for tag, a, b, c, d in matcher.get_opcodes():
        if tag == "equal":
            pairs = zip(before[a:b], after[c:d], strict=True)
            changes += [Change("same", x, y) for x, y in pairs]
        else:
            changes += _replaced(before[a:b], after[c:d])
    return changes


def _replaced(before: Sequence[Block], after: Sequence[Block]) -> list[Change]:
    """Finds which new block came from which old one, keeping the order of both."""
    changes: list[Change] = []
    first = 0
    for block in after:
        best, place = ALIKE, None
        for i in range(first, min(len(before), first + 20)):
            ratio = _alike(before[i], block, best)
            if ratio > best:
                best, place = ratio, i
        if place is None:
            changes.append(Change("added", after=block))
            continue
        changes += [Change("removed", before=b) for b in before[first:place]]
        changes.append(Change("changed", before[place], block, _words(before[place], block)))
        first = place + 1
    return changes + [Change("removed", before=b) for b in before[first:]]


def _alike(a: Block, b: Block, least: float) -> float:
    if a.kind != b.kind:
        return 0.0
    matcher = SequenceMatcher(None, a.text[:LONGEST].split(), b.text[:LONGEST].split(), False)
    if matcher.real_quick_ratio() <= least or matcher.quick_ratio() <= least:
        return 0.0
    return matcher.ratio()


def _words(a: Block, b: Block) -> list[tuple[str, str]]:
    if max(len(a.text), len(b.text)) > LONGEST:
        return [("removed", a.text), ("added", b.text)]
    old, new = _WORD.findall(a.text), _WORD.findall(b.text)
    parts: list[tuple[str, str]] = []
    for tag, i, j, k, m in SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if tag == "equal":
            parts.append(("same", "".join(new[k:m])))
            continue
        if i < j:
            parts.append(("removed", "".join(old[i:j])))
        if k < m:
            parts.append(("added", "".join(new[k:m])))
    return parts
