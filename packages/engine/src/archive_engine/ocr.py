"""Text in images. Any engine that returns words with positions can take the place of Tesseract."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from typing import Protocol

from PIL import Image


@dataclass(slots=True)
class Word:
    text: str
    x0: float
    top: float
    x1: float
    bottom: float
    size: float
    line: tuple[int, int, int] = (0, 0, 0)
    bold: bool = False


class Ocr(Protocol):
    def words(self, image: Image.Image) -> list[Word]: ...


class Tesseract:
    def __init__(self, languages: str = "eng", minimum_confidence: float = 40) -> None:
        self.languages = languages
        self.minimum_confidence = minimum_confidence

    def words(self, image: Image.Image) -> list[Word]:
        import pytesseract

        data = pytesseract.image_to_data(
            image.convert("L"), lang=self.languages, output_type=pytesseract.Output.DICT
        )
        words = []
        for i, text in enumerate(data["text"]):
            if not text.strip() or float(data["conf"][i]) < self.minimum_confidence:
                continue
            x, y, w, h = (data[key][i] for key in ("left", "top", "width", "height"))
            line = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
            words.append(Word(text, x, y, x + w, y + h, h, line))
        return words


def available_languages() -> list[str]:
    try:
        reply = subprocess.run(
            ["tesseract", "--list-langs"], capture_output=True, text=True, timeout=10, check=True
        )
    except (OSError, subprocess.SubprocessError):
        return []
    return [name for name in reply.stdout.split("\n")[1:] if name and name != "osd"]
