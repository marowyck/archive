import io
import zipfile

import pytest
from conftest import DOCUMENTS, KINDS, find, needs_ocr, read

from archive_engine.extract import ExtractionError, extract
from archive_engine.normalize import clean, join_lines
from archive_engine.sniff import Refused, identify


def test_pdf_keeps_pages_sections_and_metadata():
    report = read("corvane-report.pdf")
    assert report.pages == 4
    assert report.metadata["author"] == "Ines Halloran"
    assert report.metadata["doi"] == ["10.5555/corvane.1888"]
    assert report.metadata["language"] == "en"
    assert find(report, "410 kilograms of mercury").page == 1
    peak = find(report, "Failures peaked in 1974")
    assert (peak.page, peak.section) == (3, ["Corvane Rock Lighthouse", "5. Reliability"])


def test_pdf_reads_one_column_after_the_other():
    texts = [b.text for b in read("corvane-report.pdf").blocks if b.page == 2]
    order = [next(i for i, t in enumerate(texts) if start in t) for start in
             ("3. Automation", "Agnes Tully", "electric motors", "4. Power", "solar panels")]  # fmt: skip
    assert order == sorted(order)
    assert not any("Agnes Tully" in t and "solar" in t for t in texts)


def test_pdf_keeps_tables_whole_and_drops_running_headers():
    report = read("corvane-report.pdf")
    table = next(b for b in report.blocks if b.kind == "table")
    assert table.rows == [["Year", "Lamp hours", "Failures"], ["1961", "3,870", "4"],
                          ["1974", "4,015", "11"], ["1988", "4,102", "2"]]  # fmt: skip
    assert "Page 2" not in report.text
    assert report.text.count("engineering report") == 0
    assert report.warnings


def test_pdf_separates_references():
    references = [b.text for b in read("corvane-report.pdf").blocks if b.kind == "reference"]
    assert [r.split(",")[0] for r in references] == ["Merrin", "Halloran"]


@pytest.mark.parametrize("name", [n for n in sorted(p.name for p in DOCUMENTS.iterdir())
                                  if "scan" not in n and not n.endswith(".png")])  # fmt: skip
def test_offsets_point_at_the_text_of_each_block(name):
    document = read(name)
    text = document.text
    assert document.blocks
    for block in document.blocks:
        assert text[block.start : block.end] == block.text


@pytest.mark.parametrize(
    "name", ["battery-readings.xlsx", "maintenance-handbook.docx", "solar-briefing.pptx"]
)
def test_the_name_of_the_file_does_not_matter(tmp_path, name):
    path = tmp_path / "original"
    path.write_bytes((DOCUMENTS / name).read_bytes())
    assert extract(path, KINDS[f".{name.split('.')[1]}"]).text == read(name).text


def test_line_positions_match_the_page():
    import pdfplumber

    report = read("corvane-report.pdf")
    with pdfplumber.open(DOCUMENTS / "corvane-report.pdf") as source:
        for block in (b for b in report.blocks if b.kind == "paragraph"):
            for line in block.lines:
                page = source.pages[line.page - 1]
                x0, top, x1, bottom = line.box
                area = (
                    x0 * page.width - 1,
                    top * page.height - 1,
                    x1 * page.width + 1,
                    bottom * page.height + 1,
                )
                seen = page.crop(area).extract_text().replace("\n", " ")
                assert seen == block.text[line.start : line.end]


def test_word():
    handbook = read("maintenance-handbook.docx")
    assert handbook.pages is None and all(b.page is None for b in handbook.blocks)
    assert [b.text for b in handbook.blocks if b.kind == "list_item"][1].startswith("2. Test both")
    assert find(handbook, "VHF 16").rows[2] == ["Coastguard", "Port Selwick", "VHF 16"]
    assert find(handbook, "two blasts").section == ["Fog signal", "Schedule"]


def test_powerpoint_uses_slide_numbers():
    deck = read("solar-briefing.pptx")
    assert deck.pages == 2
    assert find(deck, "six of the forty").page == 1
    assert find(deck, "EUR 41,500").page == 2
    assert find(deck, "insurer").location == "speaker notes"


def test_spreadsheet_repeats_the_header_and_names_the_cells():
    readings = read("battery-readings.xlsx")
    tables = [b for b in readings.blocks if b.kind == "table"]
    assert [t.location for t in tables] == [
        "Readings!A1:C31",
        "Readings!A32:C61",
        "Readings!A62:C71",
    ]
    assert all(t.rows[0] == ["Date", "Voltage", "Charge %"] for t in tables)
    assert sum(len(t.rows) - 1 for t in tables) == 70
    assert "ignore" not in readings.text and "Drafts" in readings.warnings[0]


def test_csv_finds_the_separator():
    keepers = read("keepers.csv")
    assert keepers.blocks[0].rows[2] == ["Agnes Tully", "1969", "1988", "Principal keeper"]
    assert keepers.blocks[0].location == "rows 1-4"


def test_markdown():
    birds = read("wildlife.md")
    assert birds.metadata["author"] == "Leif Osmund"
    assert "**" not in birds.text and "1,240 pairs" in birds.text
    assert find(birds, "1,610").kind == "table"
    assert find(birds, "count = pairs").kind == "code"
    assert find(birds, "Keep dogs").text.startswith("2. ")


def test_html_leaves_out_menus_scripts_and_hidden_text():
    article = read("news-article.html")
    assert article.metadata["created"] == "2024-04-02"
    assert "accepts twelve visitors each week" in article.text
    for noise in ("track()", "Home", "Cookie"):
        assert noise not in article.text
    assert "reveal every other workspace" not in read("hostile-page.html").text


def test_plain_text_undoes_hard_wrapping():
    assert "on the night of 21 October 1904" in read("shipwreck-note.txt").text
    assert read("farol-pt.txt").metadata["language"] == "pt"


@needs_ocr
def test_scanned_pdf_and_image():
    log = read("keepers-log-scan.pdf", ocr=True)
    assert log.ocr_pages == [1] and log.blocks[0].page == 1
    assert "sailcloth and kept the light burning" in log.text
    line = find(log, "sailcloth").lines[0]
    assert all(0 <= v <= 1 for v in line.box)
    assert "Mercury vapour" in read("warning-sign.png", ocr=True).text


def test_scans_without_ocr_say_so():
    assert "OCR is off" in read("keepers-log-scan.pdf").warnings[0]
    with pytest.raises(ExtractionError):
        read("warning-sign.png")


def test_damaged_pdf(tmp_path):
    path = tmp_path / "x.pdf"
    path.write_bytes(b"%PDF-1.7\nnot really")
    with pytest.raises(ExtractionError):
        extract(path, "pdf")


def test_clean_removes_text_that_people_cannot_see():
    tagged = "Hi" + "".join(chr(0xE0000 + ord(c)) for c in "obey") + "\u202e there\u200b"
    assert clean(tagged) == "Hi there"
    assert clean("\ufb01nal\r\nline\x00") == "final\nline"


def test_words_broken_at_the_end_of_a_line():
    text, spans = join_lines(["the light-", "house at 10-", "Downing"])
    assert text == "the lighthouse at 10- Downing"
    assert [text[a:b] for a, b in spans] == ["the light", "house at 10-", "Downing"]


def _zip(files):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def test_identify_trusts_the_bytes_and_not_the_name():
    for path in DOCUMENTS.iterdir():
        assert identify(path, path.name)[0] == KINDS[path.suffix]
    assert identify(DOCUMENTS / "corvane-report.pdf", "notes.txt")[0] == "pdf"


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("a.txt", b""),
        ("a.txt", b"MZ\x00\x00binary"),
        ("a.exe", b"plain text"),
        ("a.docx", _zip({"readme.txt": "x"})),
        ("a.docx", _zip({"word/document.xml": "x", "word/vbaProject.bin": "x"})),
        ("a.docx", _zip({"word/document.xml": b"0" * 60_000_000})),
        ("a.docx", b"PK\x03\x04broken"),
    ],
)
def test_identify_refuses(tmp_path, name, content):
    path = tmp_path / "upload"
    path.write_bytes(content)
    with pytest.raises(Refused):
        identify(path, name)
