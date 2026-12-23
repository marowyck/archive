"""Turn a file into blocks. One module per family of formats."""

from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path

from ..blocks import Document, finish
from ..metadata import enrich
from ..ocr import Ocr
from . import image, markup, office, pdf, tables

EXTRACTORS: dict[str, Callable[[Path, Ocr | None], Document]] = {
    "pdf": pdf.extract,
    "docx": office.docx,
    "pptx": office.pptx,
    "xlsx": tables.xlsx,
    "csv": tables.csv,
    "txt": markup.text,
    "md": markup.markdown,
    "html": markup.html,
    "image": image.extract,
}


class ExtractionError(Exception):
    """The message is safe and useful to show."""


def extract(path: Path, kind: str, ocr: Ocr | None = None) -> Document:
    started = time.perf_counter()
    document = EXTRACTORS[kind](path, ocr)
    extracted = time.perf_counter()
    finish(document)
    normalized = time.perf_counter()
    enrich(document)
    done = time.perf_counter()
    spent = document.timings.get("ocr", 0)
    document.timings["extract"] = round((extracted - started) * 1000) - spent
    document.timings["normalize"] = round((normalized - extracted) * 1000)
    document.timings["metadata"] = round((done - normalized) * 1000)
    return document
