from __future__ import annotations

import time
from pathlib import Path

from ..blocks import Document
from ..layout import Page, assemble
from ..normalize import flat
from ..ocr import Ocr, Word

_OCR_DPI = 200
_MINIMUM_CHARACTERS = 20  # fewer than this and the page is probably a picture


def extract(path: Path, ocr: Ocr | None) -> Document:
    import pdfplumber
    from pdfminer.pdfdocument import PDFPasswordIncorrect
    from pdfplumber.utils.exceptions import PdfminerException

    from . import ExtractionError

    pages: list[Page] = []
    waiting: list[int] = []
    try:
        with pdfplumber.open(path) as source:
            metadata = _metadata(source.metadata or {})
            for number, page in enumerate(source.pages, 1):
                pages.append(_page(number, page))
                if sum(len(w.text) for w in pages[-1].words) < _MINIMUM_CHARACTERS and page.images:
                    waiting.append(number)
                page.close()
    except PdfminerException as error:
        if error.args and isinstance(error.args[0], PDFPasswordIncorrect):
            raise ExtractionError("This PDF is protected with a password.") from error
        raise ExtractionError("This PDF is damaged and could not be read.") from error

    warnings, spent = [], 0
    if waiting and ocr:
        started = time.perf_counter()
        _read_scans(path, pages, waiting, ocr)
        spent = round((time.perf_counter() - started) * 1000)
    elif waiting:
        warnings.append(f"{len(waiting)} scanned pages were not read, because OCR is off.")
    blocks, notes = assemble(pages)
    return Document(
        blocks, metadata, len(pages), warnings + notes,
        {"ocr": spent}, waiting if ocr else [],
    )  # fmt: skip


def _page(number: int, page) -> Page:
    words = [
        Word(
            w["text"], w["x0"], w["top"], w["x1"], w["bottom"], w["size"],
            bold="bold" in w["fontname"].lower() or "black" in w["fontname"].lower(),
        )
        for w in page.extract_words(extra_attrs=["size", "fontname"], use_text_flow=False)
    ]  # fmt: skip
    tables = []
    # Looking for tables is slow, and a table needs ruling lines to be found reliably.
    if len(page.lines) + len(page.rects) >= 4:
        for table in page.find_tables():
            rows = [[flat(cell or "") for cell in row] for row in table.extract()]
            rows = [row for row in rows if any(row)]
            if len(rows) >= 2 and max(len(row) for row in rows) >= 2:
                tables.append((table.bbox, rows))
    return Page(number, float(page.width), float(page.height), words, tables)


def _read_scans(path: Path, pages: list[Page], numbers: list[int], ocr: Ocr) -> None:
    import pypdfium2

    document = pypdfium2.PdfDocument(path)
    try:
        for number in numbers:
            source = document[number - 1]
            image = source.render(scale=_OCR_DPI / 72).to_pil()
            pages[number - 1] = Page(
                number, image.width, image.height, ocr.words(image), scanned=True
            )
            source.close()
    finally:
        document.close()


def _metadata(info: dict) -> dict:
    fields = {"title": "Title", "author": "Author", "subject": "Subject", "created": "CreationDate"}
    found = {name: flat(str(info[key])) for name, key in fields.items() if info.get(key)}
    if "created" in found:
        digits = "".join(c for c in found["created"] if c.isdigit())
        found["created"] = f"{digits[:4]}-{digits[4:6]}-{digits[6:8]}" if len(digits) >= 8 else ""
    empty = ("", "untitled", "anonymous", "(unspecified)", "(anonymous)", "unspecified")
    return {name: value for name, value in found.items() if value.lower() not in empty}
