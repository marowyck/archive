"""Spreadsheets. Long sheets become several tables that repeat the header."""

from __future__ import annotations

import csv as csv_module
import datetime
import io
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from ..blocks import Block, Document, table_text
from ..normalize import flat
from ..ocr import Ocr
from .markup import decode

ROWS_PER_TABLE = 30
MAXIMUM_ROWS = 100_000


def xlsx(path: Path, _: Ocr | None) -> Document:
    from openpyxl import load_workbook
    from openpyxl.utils import get_column_letter

    # From bytes, because the library refuses a path that does not end in .xlsx.
    book = load_workbook(io.BytesIO(path.read_bytes()), read_only=True, data_only=True)
    blocks: list[Block] = []
    warnings: list[str] = []
    try:
        for sheet in book.worksheets:
            if sheet.sheet_state != "visible":
                warnings.append(f"The hidden sheet {sheet.title} was left out.")
                continue
            blocks.append(Block("heading", flat(sheet.title), 1))
            rows = _numbered([_cell(v) for v in row] for row in sheet.iter_rows(values_only=True))

            def place(first: int, last: int, columns: int, title: str = sheet.title) -> str:
                return f"{title}!A{first}:{get_column_letter(columns)}{last}"

            blocks += _split(rows, place, warnings)
        core = book.properties
        names = {
            "title": flat(core.title or ""),
            "author": flat(core.creator or "") if core.creator != "openpyxl" else "",
            "created": core.created.date().isoformat() if core.created else "",
        }
    finally:
        book.close()
    return Document(blocks, {k: v for k, v in names.items() if v}, warnings=warnings)


def csv(path: Path, _: Ocr | None) -> Document:
    source = decode(path.read_bytes())
    try:
        dialect: Any = csv_module.Sniffer().sniff(source[:8192], ",;\t|")
    except csv_module.Error:
        dialect = csv_module.excel
    csv_module.field_size_limit(1_000_000)
    rows = _numbered(
        [flat(v) for v in row] for row in csv_module.reader(io.StringIO(source), dialect)
    )
    warnings: list[str] = []
    blocks = _split(rows, lambda first, last, _: f"rows {first}-{last}", warnings)
    return Document(blocks, warnings=warnings)


def _numbered(rows: Iterable[list[str]]) -> list[tuple[int, list[str]]]:
    """Rows that hold something, with the number they have in the file."""
    kept = []
    for number, row in enumerate(rows, 1):
        while row and not row[-1]:
            row.pop()
        if row:
            kept.append((number, row))
        if len(kept) > MAXIMUM_ROWS:
            break
    return kept


def _split(rows: list[tuple[int, list[str]]], place, warnings: list[str]) -> list[Block]:
    if len(rows) > MAXIMUM_ROWS:
        warnings.append(f"Only the first {MAXIMUM_ROWS:,} rows were read.")
        rows = rows[:MAXIMUM_ROWS]
    if not rows:
        return []
    columns = max(len(row) for _, row in rows)
    padded = [(number, row + [""] * (columns - len(row))) for number, row in rows]
    header, body = padded[0], padded[1:]
    if not body:
        return [_block([header[1]], place(header[0], header[0], columns))]
    blocks = []
    for i in range(0, len(body), ROWS_PER_TABLE):
        part = body[i : i + ROWS_PER_TABLE]
        first = header[0] if i == 0 else part[0][0]
        blocks.append(
            _block([header[1], *(r for _, r in part)], place(first, part[-1][0], columns))
        )
    return blocks


def _block(rows: list[list[str]], location: str) -> Block:
    return Block("table", table_text(rows), location=location, rows=rows)


def _cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime.datetime) and value.time() == datetime.time():
        return value.date().isoformat()
    if isinstance(value, float):
        return f"{value:.10g}"
    return flat(str(value))
