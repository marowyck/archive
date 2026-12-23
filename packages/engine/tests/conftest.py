from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from archive_engine.extract import extract
from archive_engine.ocr import Tesseract

DOCUMENTS = Path(__file__).parents[3] / "fixtures" / "documents"
KINDS = {".pdf": "pdf", ".docx": "docx", ".pptx": "pptx", ".xlsx": "xlsx", ".csv": "csv",
         ".txt": "txt", ".md": "md", ".html": "html", ".png": "image"}  # fmt: skip
needs_ocr = pytest.mark.skipif(not shutil.which("tesseract"), reason="Tesseract is not installed")


def read(name: str, ocr: bool = False):
    path = DOCUMENTS / name
    return extract(path, KINDS[path.suffix], Tesseract("eng") if ocr else None)


def find(document, text: str):
    return next(block for block in document.blocks if text in block.text)
