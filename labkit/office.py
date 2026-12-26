"""Read and write the file formats our cases use, with the standard library only.

Readers are tolerant, because solver output comes from openpyxl, python-docx,
ezdxf, LibreOffice or Excel. Writers make the smallest valid file and are
byte-for-byte reproducible, so fixtures and samples can be pinned by hash.
"""

from __future__ import annotations

import io
import re
import zipfile
from typing import NamedTuple, Optional
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape, quoteattr

MAX_PART_BYTES = 30 << 20  # solver files are untrusted: refuse a part that unpacks past this
MAX_ENTRIES = 5000

_SHEET = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
_WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


class FormatError(ValueError):
    """The bytes are not a readable file of the claimed format."""


class Cell(NamedTuple):
    """One spreadsheet cell. `cached` is False for a formula saved without its value."""

    value: object
    formula: Optional[str] = None
    cached: bool = True


class Formula(NamedTuple):
    """A formula to write; `cached=None` writes it without a value, as openpyxl does."""

    text: str
    cached: Optional[float] = None


# ---------------------------------------------------------------- zip

def open_zip(data: bytes) -> zipfile.ZipFile:
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
        if len(archive.infolist()) > MAX_ENTRIES:
            raise FormatError("too many entries")
        bad = archive.testzip() if sum(i.file_size for i in archive.infolist()) <= MAX_PART_BYTES * 4 else None
    except FormatError:
        raise
    except Exception as exc:  # zipfile raises several unrelated types on damaged input
        raise FormatError(f"not a readable zip archive ({type(exc).__name__})") from None
    if bad:
        raise FormatError(f"damaged entry {bad}")
    return archive


def read_part(archive: zipfile.ZipFile, name: str) -> bytes:
    try:
        info = archive.getinfo(name)
    except KeyError:
        raise FormatError(f"no {name} inside") from None
    if info.file_size > MAX_PART_BYTES:
        raise FormatError(f"{name} unpacks to {info.file_size} bytes")
    return archive.read(info)


def read_zip(data: bytes) -> dict:
    """Returns {entry name: bytes} for the files in an archive."""
    archive = open_zip(data)
    return {i.filename: read_part(archive, i.filename) for i in archive.infolist() if not i.is_dir()}


def write_zip(files: dict) -> bytes:
    """Zips {name: bytes|str} with fixed timestamps, so equal input gives equal bytes."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            info = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, data.encode() if isinstance(data, str) else data)
    return out.getvalue()


def _xml(data: bytes) -> ET.Element:
    try:
        return ET.fromstring(data)
    except ET.ParseError as exc:
        raise FormatError(f"damaged XML ({exc})") from None


# ---------------------------------------------------------------- xlsx

def _column(ref: str) -> int:
    n = 0
    for ch in re.match(r"[A-Z]*", ref.upper())[0]:
        n = n * 26 + ord(ch) - 64
    return n - 1


def column_name(index: int) -> str:
    name = ""
    index += 1
    while index:
        index, rest = divmod(index - 1, 26)
        name = chr(65 + rest) + name
    return name


def _shared_strings(archive: zipfile.ZipFile) -> list:
    if "xl/sharedStrings.xml" not in archive.namelist():
        return []
    strings = []
    for item in _xml(read_part(archive, "xl/sharedStrings.xml")).iter(_SHEET + "si"):
        # rich text is several runs; <rPh> holds phonetic hints, not content
        phonetic = {t for r in item.iter(_SHEET + "rPh") for t in r.iter(_SHEET + "t")}
        strings.append("".join(t.text or "" for t in item.iter(_SHEET + "t") if t not in phonetic))
    return strings


def _cell(node: ET.Element, strings: list) -> Cell:
    kind, raw, formula = node.get("t", "n"), node.find(_SHEET + "v"), node.find(_SHEET + "f")
    text = None if formula is None else (formula.text or "")
    if kind == "inlineStr":
        return Cell("".join(t.text or "" for t in node.iter(_SHEET + "t")), text)
    if raw is None or raw.text is None:
        return Cell(None, text, cached=formula is None)
    if kind == "s":
        try:
            return Cell(strings[int(raw.text)], text)
        except (ValueError, IndexError):
            raise FormatError("a cell points at a missing shared string") from None
    if kind == "b":
        return Cell(raw.text.strip() == "1", text)
    if kind in ("str", "e", "d"):
        return Cell(raw.text, text)
    try:
        return Cell(float(raw.text), text)
    except ValueError:
        return Cell(raw.text, text)


def read_xlsx(data: bytes) -> dict:
    """Returns {sheet name: [[Cell, ...], ...]} with rows and columns starting at A1."""
    archive = open_zip(data)
    strings = _shared_strings(archive)
    targets = {
        r.get("Id"): r.get("Target", "")
        for r in _xml(read_part(archive, "xl/_rels/workbook.xml.rels"))
    }
    sheets = {}
    for sheet in _xml(read_part(archive, "xl/workbook.xml")).iter(_SHEET + "sheet"):
        target = targets.get(sheet.get(_REL + "id"), "")
        path = target.lstrip("/") if target.startswith("/") else "xl/" + target
        rows: list = []
        for row in _xml(read_part(archive, path)).iter(_SHEET + "row"):
            at = int(row.get("r") or len(rows) + 1) - 1
            if at > 100000:
                raise FormatError("a row number past 100000")
            while len(rows) <= at:
                rows.append([])
            for node in row.iter(_SHEET + "c"):
                col = _column(node.get("r")) if node.get("r") else len(rows[at])
                if col > 1000:
                    raise FormatError("a column past 1000")
                while len(rows[at]) <= col:
                    rows[at].append(Cell(None))
                rows[at][col] = _cell(node, strings)
        sheets[sheet.get("name", "")] = rows
    if not sheets:
        raise FormatError("a workbook without sheets")
    return sheets


def _cell_xml(ref: str, value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, Formula):
        cached = "" if value.cached is None else f"<v>{value.cached!r}</v>"
        return f'<c r="{ref}"><f>{escape(value.text)}</f>{cached}</c>'
    if isinstance(value, bool):
        return f'<c r="{ref}" t="b"><v>{int(value)}</v></c>'
    if isinstance(value, (int, float)):
        return f'<c r="{ref}"><v>{value!r}</v></c>'
    return f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{escape(str(value))}</t></is></c>'


def write_xlsx(sheets: dict) -> bytes:
    """Writes {sheet name: rows of None, number, text, bool or Formula}."""
    head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    kind = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    package = "http://schemas.openxmlformats.org/package/2006"
    main = _SHEET[1:-1]
    ids = range(1, len(sheets) + 1)
    parts = {
        "[Content_Types].xml": head + f'<Types xmlns="{package}/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        + "".join(
            f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            for i in ids
        ) + "</Types>",
        "_rels/.rels": head + f'<Relationships xmlns="{package}/relationships">'
        f'<Relationship Id="rId1" Type="{kind}/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": head + f'<workbook xmlns="{main}" xmlns:r="{kind}"><sheets>'
        + "".join(f'<sheet name={quoteattr(n)} sheetId="{i}" r:id="rId{i}"/>' for i, n in zip(ids, sheets))
        + "</sheets></workbook>",
        "xl/_rels/workbook.xml.rels": head + f'<Relationships xmlns="{package}/relationships">'
        + "".join(f'<Relationship Id="rId{i}" Type="{kind}/worksheet" Target="worksheets/sheet{i}.xml"/>' for i in ids)
        + "</Relationships>",
    }
    for i, rows in zip(ids, sheets.values()):
        body = "".join(
            f'<row r="{r}">' + "".join(_cell_xml(f"{column_name(c)}{r}", v) for c, v in enumerate(row)) + "</row>"
            for r, row in enumerate(rows, 1)
        )
        parts[f"xl/worksheets/sheet{i}.xml"] = head + f'<worksheet xmlns="{main}"><sheetData>{body}</sheetData></worksheet>'
    return write_zip(parts)


# ---------------------------------------------------------------- docx

def _run_text(node: ET.Element) -> str:
    out = []
    for part in node.iter():
        if part.tag == _WORD + "t":
            out.append(part.text or "")
        elif part.tag == _WORD + "tab":
            out.append("\t")
        elif part.tag in (_WORD + "br", _WORD + "cr"):
            out.append("\n")
    return "".join(out)


class Document(NamedTuple):
    """A Word file as text: body paragraphs outside tables, and tables as rows of cell text."""

    paragraphs: list
    tables: list

    @property
    def text(self) -> str:
        cells = [" | ".join(row) for table in self.tables for row in table]
        return "\n".join(self.paragraphs + cells)


def read_docx(data: bytes) -> Document:
    archive = open_zip(data)
    body = _xml(read_part(archive, "word/document.xml"))
    tables, inside = [], set()
    for table in body.iter(_WORD + "tbl"):
        inside.update(table.iter(_WORD + "p"))
        tables.append([
            ["\n".join(_run_text(p) for p in cell.iter(_WORD + "p")).strip() for cell in row.iter(_WORD + "tc")]
            for row in table.iter(_WORD + "tr")
        ])
    paragraphs = [_run_text(p) for p in body.iter(_WORD + "p") if p not in inside]
    for name in archive.namelist():  # memo fields often sit in a header
        if re.fullmatch(r"word/header\d*\.xml", name):
            paragraphs += [_run_text(p) for p in _xml(read_part(archive, name)).iter(_WORD + "p")]
    return Document(paragraphs, tables)


def write_docx(blocks: list) -> bytes:
    """Writes a list of paragraphs (text) and tables (rows of cell text)."""
    head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    package = "http://schemas.openxmlformats.org/package/2006"
    border = "".join(f'<w:{s} w:val="single" w:sz="4" w:space="0" w:color="auto"/>'
                     for s in ("top", "left", "bottom", "right", "insideH", "insideV"))

    def para(text: str) -> str:
        return f'<w:p><w:r><w:t xml:space="preserve">{escape(text)}</w:t></w:r></w:p>'

    body = ""
    for block in blocks:
        if isinstance(block, str):
            body += para(block)
        else:
            rows = "".join("<w:tr>" + "".join(f"<w:tc>{para(str(c))}</w:tc>" for c in row) + "</w:tr>" for row in block)
            grid = '<w:gridCol w:w="1800"/>' * max(len(row) for row in block)
            body += f"<w:tbl><w:tblPr><w:tblBorders>{border}</w:tblBorders></w:tblPr><w:tblGrid>{grid}</w:tblGrid>{rows}</w:tbl>"
    return write_zip({
        "[Content_Types].xml": head + f'<Types xmlns="{package}/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>',
        "_rels/.rels": head + f'<Relationships xmlns="{package}/relationships"><Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>',
        "word/document.xml": head + f'<w:document xmlns:w="{_WORD[1:-1]}"><w:body>{body}<w:sectPr/></w:body></w:document>',
    })


# ---------------------------------------------------------------- dxf

class Entity(NamedTuple):
    kind: str
    layer: str
    text: str
    points: list


def read_dxf(data: bytes) -> list:
    """Returns the drawing's model entities from an ASCII DXF."""
    if data.startswith(b"AutoCAD Binary DXF"):
        raise FormatError("a binary DXF; an ASCII one is expected")
    lines = data.decode("utf-8", errors="replace").splitlines()
    pairs = []
    for code, value in zip(lines[::2], lines[1::2]):
        try:
            pairs.append((int(code.strip()), value.strip()))
        except ValueError:
            raise FormatError(f"group code expected, found {code.strip()[:30]!r}") from None
    entities, section, current = [], None, None

    def close() -> None:
        if current is not None:
            text = re.sub(r"\\P", "\n", current["text"])  # MTEXT line breaks, then its inline formatting
            text = re.sub(r"\\[A-Za-z][^;\\{}]*;|[{}]", "", text)
            entities.append(Entity(current["kind"], current["layer"], text, list(zip(current["x"], current["y"]))))

    expect_name = False
    for code, value in pairs:
        if code == 0:
            if section == "ENTITIES":
                close()
                current = None
            if value == "SECTION":
                expect_name = True
            elif value in ("ENDSEC", "EOF"):
                section = None
            elif section == "ENTITIES":
                current = {"kind": value, "layer": "0", "text": "", "x": [], "y": []}
        elif expect_name and code == 2:
            section, expect_name = value, False
        elif current is not None:
            if code == 8:
                current["layer"] = value
            elif code in (1, 3):
                current["text"] += value
            elif code in (10, 11, 20, 21):
                try:
                    current["x" if code in (10, 11) else "y"].append(float(value))
                except ValueError:
                    raise FormatError(f"coordinate expected, found {value[:30]!r}") from None
    if not any(value == "ENTITIES" for code, value in pairs if code == 2):
        raise FormatError("no ENTITIES section")
    if not any(code == 0 and value == "EOF" for code, value in pairs[-3:]):
        raise FormatError("the drawing stops before its end")
    return entities


def write_dxf(entities: list) -> bytes:
    """Writes TEXT entities (`text` set) and LINE entities (two points) as a minimal R12 DXF."""
    out = ["0", "SECTION", "2", "ENTITIES"]
    for e in entities:
        x, y = e.points[0]
        out += ["0", e.kind, "8", e.layer, "10", repr(float(x)), "20", repr(float(y)), "30", "0.0"]
        if e.kind == "TEXT":
            out += ["40", "0.25", "1", e.text]
        else:
            out += ["11", repr(float(e.points[1][0])), "21", repr(float(e.points[1][1])), "31", "0.0"]
    return ("\n".join(out + ["0", "ENDSEC", "0", "EOF"]) + "\n").encode()
