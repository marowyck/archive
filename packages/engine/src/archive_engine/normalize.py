"""Clean text without changing what it says."""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

_LIGATURES = str.maketrans(
    {
        "\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl", "\ufb03": "ffi", "\ufb04": "ffl",
        "\ufb05": "st", "\ufb06": "st", "\u00a0": " ", "\u2007": " ", "\u202f": " ",
        "\u00ad": "", "\u200b": "", "\u200c": "", "\u2060": "", "\ufeff": "",
    }
)  # fmt: skip
# Invisible characters that can hide text from the reader but not from a model.
_HIDDEN = re.compile("[\u202a-\u202e\u2066-\u2069\U000e0000-\U000e007f]")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")
_SPACES = re.compile(r"[ \t]+")


def clean(text: str) -> str:
    """Characters only. Line breaks stay."""
    text = unicodedata.normalize("NFC", text.translate(_LIGATURES))
    text = _CONTROL.sub("", _HIDDEN.sub("", text.replace("\r\n", "\n").replace("\r", "\n")))
    return "\n".join(line.rstrip() for line in text.split("\n"))


def flat(text: str) -> str:
    """Clean text on a single line."""
    return _SPACES.sub(" ", clean(text).replace("\n", " ")).strip()


def join_lines(lines: list[str]) -> tuple[str, list[tuple[int, int]]]:
    """Join the lines of a paragraph and say where each one ended up.

    A word broken with a hyphen at the end of a line is put back together.
    """
    text, spans = "", []
    for line in lines:
        if not line:
            spans.append((len(text), len(text)))
            continue
        if len(text) > 1 and text[-1] in "-\u2010" and text[-2].isalpha() and line[0].islower():
            text = text[:-1]
            if spans:
                spans[-1] = (spans[-1][0], len(text))
        elif text:
            text += " "
        spans.append((len(text), len(text) + len(line)))
        text += line
    return text, spans


@lru_cache(maxsize=4096)
def _bare(character: str) -> str:
    first, *marks = unicodedata.normalize("NFD", character)
    return first if marks and all(unicodedata.combining(m) for m in marks) else character


def fold(text: str) -> str:
    """Without accents, and with exactly the same length, so positions still match."""
    return text if text.isascii() else "".join(map(_bare, text))
