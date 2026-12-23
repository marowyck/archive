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
    problems: list[str] = field(default_factory=list)  # no_source, wrong_quote, number or name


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


_WORD = re.compile(r"[^\W\d_][^\W_]+")
_OPENING = re.compile(r"(?:^|[.!?:]\s+)[\"'“‘«(]*$")


def _names(text: str, question: str) -> set[str]:
    """Words written as names. The first word of a sentence counts only if the question has it."""
    inside, first = set(), set()
    words = list(_WORD.finditer(text))
    for word in words:
        if word[0][0].isupper() and len(word[0]) > 2:
            opens = _OPENING.search(text[: word.start()])
            (first if opens else inside).add(word[0])
    if len(inside) > 0.4 * len(words):  # a title, or German, where every noun has a capital
        return set()
    asked = {w[0] for w in _WORD.finditer(question) if not _OPENING.search(question[: w.start()])}
    return {fold(name).lower() for name in inside | (first & asked)}


def _words(text: str) -> set[str]:
    return {word.lower() for word in _WORD.findall(fold(text))}


def verify(
    answer: Any, passages: Sequence[str], question: str = "", about: Sequence[str] = ()
) -> list[Statement]:
    """Statements with only the citations that are really there, and what is wrong with the rest.

    `answer` is what a model returned, so nothing about its shape is taken for granted. `about` has
    the title, author and headings of each passage, which can hold a name that the passage leaves out.
    """
    items = answer.get("statements") if isinstance(answer, dict) else None
    statements: list[Statement] = []
    said: dict[str, Statement] = {}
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
            # The question does not count here: a model likes to repeat the name it was asked about.
            places = {citation.source for citation in statement.citations}
            words = _words(" ".join([passages[i] for i in places]))
            words |= _words(" ".join([about[i] for i in places if i < len(about)]))
            if _names(text, question) - words:
                statement.problems.append("name")
        # A small model says the same thing several times, each with another source.
        before = said.setdefault(text.lower(), statement)
        if before is not statement:
            _join(before, statement)
            continue
        statements.append(statement)
    return statements


def _join(statement: Statement, again: Statement) -> None:
    """The best supported of the two, with the sources of both."""
    if again.citations and (not statement.citations or not again.problems):
        statement.problems = again.problems
    statement.citations += [c for c in again.citations if c not in statement.citations]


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
