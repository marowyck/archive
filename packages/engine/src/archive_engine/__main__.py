"""Extract one file in a separate process, with limits and without the server's secrets.

python -m archive_engine FILE KIND OUTPUT [--ocr eng+por]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .extract import ExtractionError, extract
from .ocr import Tesseract


def main() -> int:
    parser = argparse.ArgumentParser(prog="archive_engine")
    parser.add_argument("file", type=Path)
    parser.add_argument("kind")
    parser.add_argument("output", type=Path)
    parser.add_argument("--ocr", default="")
    parser.add_argument("--memory", type=int, default=0, help="limit in MB")
    options = parser.parse_args()
    if options.memory:
        import resource

        limit = options.memory * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
    try:
        document = extract(
            options.file, options.kind, Tesseract(options.ocr) if options.ocr else None
        )
    except ExtractionError as error:
        print(error, file=sys.stderr)
        return 2
    options.output.write_text(json.dumps(document.to_json(), ensure_ascii=False), "utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
