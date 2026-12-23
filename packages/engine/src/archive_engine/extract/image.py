from __future__ import annotations

import time
from pathlib import Path

from ..blocks import Document
from ..layout import Page, assemble
from ..ocr import Ocr


def extract(path: Path, ocr: Ocr | None) -> Document:
    from PIL import Image, ImageOps, ImageSequence

    from . import ExtractionError

    if ocr is None:
        raise ExtractionError("Images need OCR, which is off on this server.")
    pages = []
    started = time.perf_counter()
    with Image.open(path) as source:  # a TIFF can hold several pages
        for number, frame in enumerate(ImageSequence.Iterator(source), 1):
            image = ImageOps.exif_transpose(frame).convert("RGB")
            pages.append(Page(number, image.width, image.height, ocr.words(image), scanned=True))
    blocks, warnings = assemble(pages)
    if not blocks:
        warnings.append("No text was found in this image.")
    spent = round((time.perf_counter() - started) * 1000)
    return Document(blocks, {}, len(pages), warnings, {"ocr": spent}, [p.number for p in pages])
