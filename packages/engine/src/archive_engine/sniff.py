"""Decide what a file is from its bytes, and refuse what looks dangerous."""

from __future__ import annotations

import zipfile
from pathlib import Path, PurePosixPath

MEDIA_TYPES = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "csv": "text/csv",
    "txt": "text/plain",
    "md": "text/markdown",
    "html": "text/html",
}
_TEXT = {
    ".txt": "txt",
    ".md": "md",
    ".markdown": "md",
    ".html": "html",
    ".htm": "html",
    ".csv": "csv",
}
_OFFICE = {"word/document.xml": "docx", "ppt/presentation.xml": "pptx", "xl/workbook.xml": "xlsx"}
_IMAGES = (
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"II*\x00", "image/tiff"),
    (b"MM\x00*", "image/tiff"),
)
MAXIMUM_EXPANDED = 1024 * 1024 * 1024
MAXIMUM_RATIO = 200
MAXIMUM_ENTRIES = 20_000


class Refused(Exception):
    """The message is safe and useful to show."""


def identify(path: Path, filename: str) -> tuple[str, str]:
    """The kind and media type. The name only decides between text formats."""
    with path.open("rb") as file:
        start = file.read(4096)
    if not start:
        raise Refused("This file is empty.")
    if b"%PDF-" in start[:1024]:
        return "pdf", MEDIA_TYPES["pdf"]
    if start.startswith(b"PK\x03\x04"):
        kind = _office(path)
        return kind, MEDIA_TYPES[kind]
    for signature, media_type in _IMAGES:
        if start.startswith(signature):
            return "image", media_type
    if start.startswith(b"RIFF") and start[8:12] == b"WEBP":
        return "image", "image/webp"
    suffix = PurePosixPath(filename.lower()).suffix
    if suffix in _TEXT and _is_text(start):
        kind = _TEXT[suffix]
        return kind, MEDIA_TYPES[kind]
    raise Refused(
        "This format is not supported. Use PDF, DOCX, PPTX, XLSX, CSV, TXT, Markdown, HTML or an image."
    )


def _office(path: Path) -> str:
    try:
        with zipfile.ZipFile(path) as archive:
            entries = archive.infolist()
    except zipfile.BadZipFile as error:
        raise Refused("This file is damaged.") from error
    expanded = sum(entry.file_size for entry in entries)
    if (
        len(entries) > MAXIMUM_ENTRIES
        or expanded > MAXIMUM_EXPANDED
        or (expanded > 50_000_000 and expanded > MAXIMUM_RATIO * path.stat().st_size)
    ):
        raise Refused("This file expands to far more than its size, so it was refused.")
    names = {entry.filename for entry in entries}
    if any(name.endswith("vbaProject.bin") for name in names):
        raise Refused("Files with macros are not accepted. Save a copy without them.")
    for name, kind in _OFFICE.items():
        if name in names:
            return kind
    raise Refused("ZIP files are not supported. Upload the documents inside it.")


def _is_text(start: bytes) -> bool:
    if start[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return True
    return b"\x00" not in start
