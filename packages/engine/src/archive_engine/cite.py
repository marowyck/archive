"""Checks what a model wrote against the passages it was given.

A quotation counts only if its words are in the passage, in the same order. Differences that do not
change the words, such as spaces, line breaks, capitals and the shape of quotation marks, are
allowed. Nothing here guesses: a quotation that is almost right is wrong.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from .normalize import fold

_SAME = str.maketrans({"“": '"', "”": '"', "„": '"', "«": '"', "»": '"', "’": "'", "‘": "'",
                       "–": "-", "—": "-", "‑": "-", "−": "-"})  # fmt: skip
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
_EDGE = " \t\n\"'.,;:!?…()[]"
SHORTEST = 6  # letters and digits. "the" can be found anywhere and proves nothing.


@dataclass(frozen=True, slots=True)
class Citation:
    source: int  # position in the list of passages, from 0
    start: int  # inside the passage
    end: int


@dataclass(slots=True)
class Statement:
    text: str
    citations: list[Citation] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)  # no_source, wrong_quote or number


def _comparable(text: str) -> tuple[str, list[int]]:
    """Text to compare, and where each of its characters was."""
    characters, positions = [], []
    space = True
    for i, character in enumerate(fold(text).translate(_SAME)):
        if character.isspace():
            if not space:
                characters.append(" ")
                positions.append(i)
            space = True
            continue
        for lower in character.lower():
            characters.append(lower)
            positions.append(i)
        space = False
    return "".join(characters), positions


def locate(quote: str, text: str, shortest: int = SHORTEST) -> tuple[int, int] | None:
    """Where a quotation is in a text, or nothing."""
    wanted, _ = _comparable(unicodedata.normalize("NFC", quote).strip(_EDGE + "“”‘’«»"))
    wanted = wanted.strip()
    if sum(character.isalnum() for character in wanted) < shortest:
        return None
    where, positions = _comparable(text)
    # At the edges of words only: "art" is not a quotation from "heart".
    pattern = rf"(?<!\w){re.escape(wanted)}(?!\w)"
    match = re.search(pattern, where)
    return (positions[match.start()], positions[match.end() - 1] + 1) if match else None


def _numbers(text: str) -> set[str]:
    return {re.sub(r"[.,]", "", number) for number in _NUMBER.findall(text)}


def verify(answer: Any, passages: Sequence[str], question: str = "") -> list[Statement]:
    """Statements with only the citations that are really there, and what is wrong with the rest.

    `answer` is what a model returned, so nothing about its shape is taken for granted.
    """
    items = answer.get("statements") if isinstance(answer, dict) else None
    statements = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict) or not isinstance(item.get("text"), str):
            continue
        text = " ".join(item["text"].split())
        if not text:
            continue
        statement = Statement(text)
        given = item.get("citations")
        given = [c for c in given if isinstance(c, dict)] if isinstance(given, list) else []
        for citation in given:
            found = _find(citation, passages)
            if found and found not in statement.citations:
                statement.citations.append(found)
        if not statement.citations:
            statement.problems.append("wrong_quote" if given else "no_source")
        else:
            known = _numbers(question)
            for citation in statement.citations:
                known |= _numbers(passages[citation.source])
            if _numbers(text) - known:
                statement.problems.append("number")
        statements.append(statement)
    return statements


def _find(citation: dict[str, Any], passages: Sequence[str]) -> Citation | None:
    quote, source = citation.get("quote"), citation.get("source")
    if not isinstance(quote, str):
        return None
    order = list(range(len(passages)))
    if isinstance(source, int) and 1 <= source <= len(passages):
        # A wrong number with the right words is corrected. The words are what is checked.
        order.sort(key=lambda i: i != source - 1)
    for i in order:
        if span := locate(quote, passages[i]):
            return Citation(i, *span)
    return None


_TEXT = re.compile(r'"text"\s*:\s*"((?:[^"\\]|\\.)*)', re.DOTALL)


def draft(partial: str) -> str:
    """The sentences in an answer that is still being written as JSON."""
    parts = []
    for match in _TEXT.finditer(partial):
        value = re.sub(r"\\(?:u[0-9a-fA-F]{0,3})?$", "", match.group(1))
        try:
            parts.append(json.loads(f'"{value}"', strict=False))
        except ValueError:
            continue
    return " ".join(part.strip() for part in parts if part.strip())
