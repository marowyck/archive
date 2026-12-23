"""What can be read about a document from the document itself."""

from __future__ import annotations

import re

from .blocks import Document

_DOI = re.compile(r"\b10\.\d{4,9}/[^\s\"<>|]+[^\s\"<>|.,;)\]]")
_ISBN = re.compile(r"\bISBN(?:-1[03])?:?\s*((?:97[89][- ]?)?\d[\d -]{7,14}[\dXx])\b")
_URL = re.compile(r"https?://[^\s\"<>|)\]]+[^\s\"<>|)\].,;:]")
_LIMIT = 50


def enrich(document: Document) -> None:
    text = document.text
    metadata = document.metadata
    first = next((b.text for b in document.blocks if b.kind == "heading"), "")
    if first and not metadata.get("title"):
        metadata["title"] = first[:200]
    metadata["words"] = len(re.findall(r"\w+", text))
    metadata["language"] = language(text)
    for name, pattern in (("doi", _DOI), ("isbn", _ISBN), ("links", _URL)):
        found = list(dict.fromkeys(pattern.findall(text)))[:_LIMIT]
        if found:
            metadata[name] = found


def language(text: str) -> str:
    """A two-letter code, or nothing when there is too little text to tell."""
    if len(re.findall(r"[^\W\d_]{2,}", text)) < 8:
        return ""
    import py3langid

    middle = max(0, len(text) // 2 - 5000)
    return py3langid.classify(text[:10_000] + " " + text[middle : middle + 10_000])[0]
