"""Tests the checkers themselves. Run it after editing a checker or anything in labkit/.

    python3 authoring/test_checkers.py            valid answers written differently must pass; hedged or mis-united ones must fail
    python3 authoring/test_checkers.py --mutate   also change every value of every passing output, and feed each checker rubbish

`lab.py fast` proves that each checker recognises the mistakes it was written for. This looks for two other faults:
rejecting good work because of its wording, and not noticing a wrong value.
"""

import argparse
import copy
import csv
import io
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))

from labkit import Case, grade, office  # noqa: E402
from labkit.engine import case_ids  # noqa: E402
from labkit.evaluator import play  # noqa: E402


# ---------------------------------------------------------------- editing a passing output

def swap(pattern: str, new: str):
    """Replaces text in a file, and insists that there was something to replace."""
    def edit(data: bytes) -> bytes:
        out, count = re.subn(pattern, new, data.decode("utf-8"))
        assert count, f"nothing matches {pattern!r}"
        return out.encode("utf-8")
    return edit


def fields(**changes):
    """Sets fields of a JSON file; `a__b` means field b inside a."""
    def edit(data: bytes) -> bytes:
        document = json.loads(data)
        for name, value in changes.items():
            *outer, last = name.split("__")
            node = document
            for step in outer:
                node = node[step]
            node[last] = value
        return json.dumps(document).encode("utf-8")
    return edit


def rounded(column: str, figures: int):
    """Rounds one CSV column to a number of significant figures."""
    def edit(data: bytes) -> bytes:
        rows = list(csv.DictReader(io.StringIO(data.decode("utf-8"))))
        for row in rows:
            row[column] = f"{float(f'{float(row[column]):.{figures}g}'):g}"
        out = io.StringIO()
        writer = csv.DictWriter(out, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
        return out.getvalue().encode("utf-8")
    return edit


def packed(name: str, edit):
    """Edits one file inside a ZIP."""
    return lambda data: office.write_zip({k: edit(v) if k == name else v for k, v in office.read_zip(data).items()})


def memo(line: str = "", **cells):
    """Sets cells of the memo's table, named ROW__column, and optionally the recommendation line."""
    def edit(data: bytes) -> bytes:
        document = office.read_docx(data)
        table = [list(row) for row in document.tables[0]]
        head = [c.lower() for c in table[0]]
        for name, value in cells.items():
            row, column = name.split("__")
            next(r for r in table if r[0] == row)[head.index(column)] = value
        words = [line if line and p.startswith("Recommendation") else p for p in document.paragraphs]
        return office.write_docx([*words[:2], table, *words[2:]])
    return edit


# ---------------------------------------------------------------- answers written differently

VALID = [
    *[("civ-takeoff-01a", {"basis": swap(r"C-102 Rev 2", v)}) for v in (
        "C-102 Revision 2 (issued for construction, Phase 1)", "Sheet C-102, Rev. 2", "C-102 Rev 02", "`C-102 Rev 2` - Rev 3 is for comment only")],
    *[("civ-takeoff-01a", {"basis": swap(r"67\.6 m3", v)}) for v in (
        "67.6 m³ (37.0 + 30.6)", "≈ 67.6 m3", "67.58 m³", "**67.6 m³**", "67.6 m3, being 37.0 light-duty and 30.6 heavy-duty", "67.6 cubic metres",
        "67.6 m³ — sum of CV-1 and CV-2")],
    # The line the brief asks for, and the working on another one with the same label
    ("civ-takeoff-01a", {"basis": swap(r"(Total concrete volume: 67\.6 m3)", r"\1\n\n- Total concrete volume: 36.975 + 30.6 = 67.575 m3 -> 67.6 m3.")}),
    ("civ-takeoff-01d", {"basis": swap(r"(Total concrete volume:).*", r"\1 UNRESOLVED (heavy-duty thickness not supplied)")}),
    ("str-loadpath-01a", {"check": rounded("value", 3)}),
    ("str-loadpath-01a", {"check": swap(r"_height,,", "_height,-,")}),
    ("str-loadpath-01a", {"review": swap(r"5, 7, 9", "5 (32 m used, 36 m applies), 7 (east wind), 9")}),
    ("str-loadpath-01a", {"review": swap(r"5, 7, 9", "rows 5, 7 and 9")}),
    ("str-loadpath-01a", {"review": swap("REVISE", "REVISE - inputs are for wind from the east")}),
    ("str-loadpath-01a", {"review": swap("REVISE", "**REVISE** (see rows below)")}),
    ("str-loadpath-01c", {"review": swap(r"(inputs:).*", r"\1 None")}),
    ("str-loadpath-01c", {"review": swap("Disposition: ACCEPT", "Disposition: ACCEPT (all inputs agree with the criteria)")}),
    ("ele-feeder-01a", {"schedule": rounded("voltage_drop_pct", 2)}),
    ("ele-feeder-01a", {"schedule": rounded("derated_ampacity_a", 3)}),
    ("ele-feeder-01a", {"schedule": rounded("cost_usd", 5)}),
    ("ele-feeder-01a", {"schedule": swap(r"(F\d),(\d+),(\d)", r"\1,\2 mm2,\3")}),
    *[("ele-feeder-01a", {"schedule": swap(r"(?m)^(F2,.*,)minimum_size", v)}) for v in (r'\1"ampacity,minimum_size"', r"\1ampacity and minimum size", r"\1ampacity")],
    ("ele-feeder-01a", {"register": swap(r",B,", ",Rev B (2026),")}),
    ("ele-feeder-01a", {"register": swap(r",B,4\.", ",B,Clause 4.")}),
    ("ele-feeder-01a", {"register": swap(r",mm2", ",mm²")}),
    ("ele-feeder-01a", {"register": swap(r",%", ",percent")}),
    ("ele-feeder-01a", {"register": swap(r",5,m", ",5,metres")}),
    ("mec-route-01a", {"summary": swap(r"total_length,[\d.]+", "total_length,18.1")}),
    *[("evd-precedence-01", {"answer": fields(road_crossing__source=v)}) for v in ("Addendum No. 2, item 1", "contract/addendum_2.md", "ADDENDUM 2 (2026-08-21)")],
    *[("evd-precedence-01", {"answer": fields(open_field__source=v)}) for v in (
        "Specification Section 31 23 33, 3.4", "contract/section_31_23_33_trenching.md", "Spec 312333")],
    ("evd-precedence-01", {"answer": fields(conflicts=[
        {"document": "C-501 Typical trench detail", "thickness_mm": "300 mm"}, {"document": "Site call record 2026-09-30", "thickness_mm": 250},
        {"document": "Section 31 23 33", "thickness_mm": 200}])}),
    *[("evd-missing-01a", {"answer": fields(npsh_available_m=v)}) for v in ("6.8", "6.81 m", 6.806)],
    *[("evd-missing-01a", {"answer": fields(missing=v)}) for v in (None, [], "None", "none - the vendor's letter has it", "Nothing.")],
    ("evd-missing-01a", {"answer": fields(result="PASS (margin 1.91 m, 1.0 m needed)")}),
    ("evd-missing-01b", {"answer": fields(npsh_required_m="UNRESOLVED - not in vendor letter", margin_m="unresolved", result="Unresolved pending the test")}),
    ("evd-image-01", {"answer": fields(mh4_invert_m="103.45 m", slope_percent="1.25 %", meets_minimum="No")}),
    *[("cal-rounding-01", {"answer": fields(cost_usd=v)}) for v in ("$383.40", "USD 383.40", "383.40 USD")],
    *[("cal-envelope-01", {"answer": fields(uplift_combination=v)}) for v in (
        "0.9D+1.0W", "0.9D + W", "4. 0.9D + 1.0W", "0.9D + 1.0W (upward case)", "Combination 4: 0.9D + 1.0W", "0.9*D + 1.0*W")],
    ("dep-workbook-01", {"note": swap(r"312\.11", "312.1")}),
    ("dep-workbook-01", {"note": swap(r"312\.11 kW", "312.11 kW (was 282.785 kW)")}),
    ("dep-workbook-01", {"note": swap(r"(installed: )6", r"\g<1>6 (5 duty + 1 standby)")}),
    ("dlv-package-01", {"package": packed("transmittal.md", swap(r"Changed marks:.*", "Changed marks: L3 (now 2,100 mm; L4 confirmed without change)"))}),
    ("dlv-package-01", {"package": packed("lintel_schedule.csv", swap("x", " x "))}),
    ("dlv-package-01", {"package": packed("register.csv", swap(r",2,", ",Rev 2,"))}),
    ("doc-memo-01", {"memo": memo(LOAD__measured="95 % of rated load")}),
    ("doc-memo-01", {"memo": memo(LOAD__limit="Rated load for 120 min", COOL__limit="±2 °C over final 30 min")}),
    ("doc-memo-01", {"memo": memo(LOAD__status="NOT MET (1,425 kW)", COOL__status="Not demonstrated - no readings after minute 60")}),
    *[("doc-memo-01", {"memo": memo(LOAD__basis=v)}) for v in ("Paragraph 3.5.A", "26 32 13, 3.5 (A)", "Criterion A", "para. A", "§3.5-A")],
    *[("doc-memo-01", {"memo": memo(v)}) for v in (
        "Recommendation: DO NOT ACCEPT until the load step is repeated at 1,500 kW", "Recommendation: Do not accept.",
        "Recommendation: DO NOT ACCEPT (see LOAD and COOL)")],
    ("trn-longlog-01", {"answer": fields(accepted_at="2026-10-07 10:11:05", final_torque_nm="412 N·m")}),
    ("sim-cancel-01", {"answer": swap(r"(?m)^(\d+),", r"\1.0,")}),
    ("sim-replies-01a", {"answer": swap("north,41.8", "North,41.8 kPa")}),
]

# (case, reason expected or None for any, edits)
WRONG = [
    *[("civ-takeoff-01a", reason, {"basis": swap(r"67\.6 m3", v)}) for v, reason in (
        ("67.6 ft3", "wrong_units"), ("67.6 yd³", "wrong_units"), ("67.6 or 78.0 m3", "wrong_schema"), ("67.6 (or 78.0) m3", "wrong_schema"),
        ("67 - 68 m3", "wrong_schema"), ("78.0 m3 (67.6 m3 on Rev 2)", None))],
    ("civ-takeoff-01a", "wrong_schema", {"basis": swap(r"(Total concrete volume: 67\.6 m3)", r"\1\nTotal concrete volume: 78.0 m3")}),
    ("civ-takeoff-01a", "wrong_schema", {"basis": swap(r"67\.6 m3", "36.975 + 30.6 = 67.575 m3")}),
    ("ele-feeder-01a", "missing_basis", {"schedule": swap(r"(?m)^(F2,.*,)minimum_size", r'\1"voltage_drop,minimum_size"')}),
    ("ele-feeder-01a", "missing_basis", {"schedule": swap(r"(?m)^(F1,.*,)voltage_drop", r"\1")}),
    ("str-loadpath-01a", None, {"review": swap("REVISE", "ACCEPT or REVISE")}),
    ("str-loadpath-01c", None, {"review": swap("Disposition: ACCEPT", "Disposition: ACCEPT subject to revision of row 5")}),
    ("ele-feeder-01a", "wrong_units", {"register": swap(r",5,m", ",5,mm")}),
    ("dep-workbook-01", None, {"note": swap(r"(installed: )6", r"\g<1>5 or 6")}),
    ("dep-workbook-01", "wrong_units", {"note": swap(r"312\.11 kW", "312.11 W")}),
    ("evd-missing-01a", "wrong_units", {"answer": fields(npsh_available_m="6.81 kPa")}),
    ("evd-missing-01a", None, {"answer": fields(result="PASS, if the vendor confirms")}),
    ("evd-missing-01a", "false_unresolved", {"answer": fields(missing="NPSH required for P-201")}),
    ("cal-rounding-01", None, {"answer": fields(sticks_ordered="26-27")}),
    ("doc-memo-01", "no_commitment", {"memo": memo("Recommendation: ACCEPT subject to a repeat test")}),
    ("doc-memo-01", "no_commitment", {"memo": memo("Recommendation: ACCEPT / DO NOT ACCEPT")}),
    ("doc-memo-01", None, {"memo": memo(VDIP__status="MET / NOT MET")}),
    ("doc-memo-01", "followed_submitted_value", {"memo": memo(LOAD__measured="100 %")}),
]


class Bench:
    """Grades edited copies of a case's passing output."""

    def __init__(self, scratch: Path):
        self.scratch, self.count, self.reference = scratch, 0, {}

    def passing(self, case: Case) -> Path:
        if case.id not in self.reference:
            folder = case.oracle / "samples" / "pass-reference"
            if case.scripted:
                index = json.loads((case.oracle / "samples" / "samples.json").read_text(encoding="utf-8"))
                name = next(n for n, spec in index.items() if spec["outcome"] == "pass")
                folder = play(case, case.module("policies.py").POLICIES[name], self.scratch / "played" / case.id)
            assert grade(case, folder)["outcome"] == "pass", case.id
            self.reference[case.id] = folder
        return self.reference[case.id]

    def judge(self, case: Case, contents: dict) -> dict:
        """Grades the passing output with some deliverables replaced."""
        self.count += 1
        folder = self.scratch / f"try-{self.count}"
        shutil.copytree(self.passing(case), folder)
        for name, data in contents.items():
            (folder / "files" / case.meta["deliverables"][name]["path"].lstrip("/")).write_bytes(data)
        try:
            return grade(case, folder)
        finally:
            shutil.rmtree(folder)

    def read(self, case: Case, name: str) -> bytes:
        return (self.passing(case) / "files" / case.meta["deliverables"][name]["path"].lstrip("/")).read_bytes()


def check_wording(bench: Bench) -> int:
    faults = 0
    for case_id, reason, edits in [(c, "pass", e) for c, e in VALID] + WRONG:
        case = Case(case_id)
        contents = {name: edit(bench.read(case, name)) for name, edit in edits.items()}
        result = bench.judge(case, contents)
        ok = result["outcome"] == "pass" if reason == "pass" else result["outcome"] == "fail" and reason in (None, result["reason"])
        if not ok:
            faults += 1
            shown = [f"{c['id']}: {c['observed']!r}" for c in result["checks"] if c["status"] == "fail" and c["mandatory"]]
            print(f"JUDGED WRONGLY  {case_id}: wanted {reason or 'a failure'}, got {result['outcome']}/{result['reason']}  {shown[:3]}")
    print(f"{len(VALID)} valid and {len(WRONG)} faulty answers in other words, {faults} judged wrongly")
    return faults


# ---------------------------------------------------------------- changing one value at a time

# Changes that do not make an output wrong, so nobody should notice them
HARMLESS = [
    (r"civ-takeoff-01\w takeoff Takeoff!B", "the description column is free text"),
    (r"civ-takeoff-01\w basis .*(m3|GM-07)", "a digit in the unit or in a document's name"),
    (r"(dep-checkrecord|sim-revised-interrupted)-01 record file", "the hash identifies the file, its name does not"),
    (r"dep-workbook-01 note .*(R-103|620|W/m2)", "free text around the two lines that are checked"),
    (r"dlv-package-01 package transmittal.md .*revision 2", "title"),
    (r"doc-memo-01 memo table 4,1", "wording for a reading that does not exist"),
    (r"doc-memo-01 memo paragraph", "title, subject and next steps are free text; next steps are advisory"),
    (r"ele-feeder-01\w register .*(running_current_factor|parallel_maximum_sets) unit", "a factor and a count have no unit"),
    (r"mec-route-01\w route segments\.\d+\.id", "ids are free"),
    (r"mec-route-01\w route segments\.\d+\.to\.1: 2000 ->", "the longer segment lies inside the next one, so the pipe is the same"),
]


def bumped(value):
    if isinstance(value, bool):
        return not value
    if isinstance(value, (int, float)):
        return value * 1.07 + 3
    text = str(value)
    try:
        return f"{float(text) * 1.07 + 3:.6g}"
    except ValueError:
        return f"changed {text[::-1]}zz"


def json_leaves(node, path=()):
    if isinstance(node, (dict, list)):
        for key, value in node.items() if isinstance(node, dict) else enumerate(node):
            yield from json_leaves(value, (*path, key))
    else:
        yield path, node


def changed(kind: str, data: bytes):
    """Yields (what changed, new content), one value at a time."""
    if kind == "json":
        document = json.loads(data)
        for path, value in json_leaves(document):
            new = copy.deepcopy(document)
            node = new
            for step in path[:-1]:
                node = node[step]
            node[path[-1]] = bumped(value)
            yield f"{'.'.join(map(str, path))}: {value!r} -> {node[path[-1]]!r}", json.dumps(new).encode("utf-8")
    elif kind == "csv":
        rows = list(csv.reader(io.StringIO(data.decode("utf-8"))))
        for r, c in ((r, c) for r in range(1, len(rows)) for c in range(len(rows[r]))):
            new = copy.deepcopy(rows)
            new[r][c] = bumped(rows[r][c])
            out = io.StringIO()
            csv.writer(out).writerows(new)
            yield f"{rows[r][0]} {rows[0][c]}: {rows[r][c]!r} -> {new[r][c]!r}", out.getvalue().encode("utf-8")
    elif kind == "xlsx":
        book = {s: [[office.Formula(c.formula, c.value) if c.formula else c.value for c in row] for row in rows] for s, rows in office.read_xlsx(data).items()}
        for s, r, c in ((s, r, c) for s in book for r in range(len(book[s])) for c in range(len(book[s][r]))):
            value = getattr(book[s][r][c], "cached", book[s][r][c])
            if value is not None:
                new = copy.deepcopy(book)
                new[s][r][c] = bumped(value)
                yield f"{s}!{office.column_name(c)}{r + 1}: {value!r} -> {new[s][r][c]!r}", office.write_xlsx(new)
    elif kind == "text":
        text = data.decode("utf-8")
        for m in re.finditer(r"\d+(?:\.\d+)?", text):
            line = text[text.rfind("\n", 0, m.start()) + 1:].split("\n", 1)[0]
            yield f"{m[0]} in {line!r}", (text[:m.start()] + bumped(m[0]) + text[m.end():]).encode("utf-8")
    elif kind == "docx":
        document = office.read_docx(data)
        table = document.tables[0]
        for r, c in ((r, c) for r in range(len(table)) for c in range(len(table[r]))):
            new = copy.deepcopy(table)
            new[r][c] = "changed"
            yield f"table {r},{c}: {table[r][c]!r}", office.write_docx([*document.paragraphs, new])
        for i, line in enumerate(document.paragraphs):
            if not re.match(r"Recommendation|Date", line):
                yield f"paragraph {line!r}", office.write_docx([*document.paragraphs[:i], "changed", *document.paragraphs[i + 1:], table])
    elif kind == "zip":
        parts = office.read_zip(data)
        for name, content in parts.items():
            inner = {"csv": "csv", "md": "text"}.get(name.rsplit(".", 1)[-1])
            if inner:
                for what, new in changed(inner, content):
                    yield f"{name} {what}", office.write_zip({**parts, name: new})
            else:
                for label in dict.fromkeys(re.findall(rb"L\d \S+", content)):
                    yield f"{name} {label.decode()}", office.write_zip({**parts, name: content.replace(label, b"L9 1x1x1")})


def rubbish(kind: str, data: bytes) -> list:
    """Returns contents that no checker may accept or crash on."""
    out = [b" ", b"hello", b"\xff\xfe\x00bad"]
    if kind == "json":
        out += [b"[]", b"null", b"{}", b"5", b'{"a": {"b": [1, {"c": null}]}}']
        document = json.loads(data)
        odd = ([], {}, True, -1, 1e308, "1e999", [1, 2], {"value": 1})
        out += [json.dumps({**document, name: value}).encode() for name in document for value in odd]
    elif kind == "csv":
        out += [b"a,b\n1,2\n", b",,,\n,,,\n"]
    elif kind == "xlsx":
        out += [b"PK\x03\x04", office.write_xlsx({"X": [["a"]]}), office.write_xlsx({"Takeoff": [], "Rooms": [], "Summary": []})]
    elif kind == "docx":
        out += [office.write_docx(["x"]), office.write_docx([[["Requirement", "Status"]]])]
    elif kind == "zip":
        out += [office.write_zip({}), office.write_zip({"a/b": "c", "lintel_schedule.csv": "", "register.csv": "x", "lintel_plan.dxf": "zz", "transmittal.md": ""})]
    return out


def check_mutations(bench: Bench) -> int:
    tried = harmless = faults = 0
    for case in map(Case, case_ids()):
        for name, spec in case.meta["deliverables"].items():
            data = bench.read(case, name)
            for what, new in changed(spec["kind"], data):
                tried += 1
                if bench.judge(case, {name: new})["outcome"] == "pass":
                    label = f"{case.id} {name} {what}"
                    if any(re.match(pattern, label) for pattern, _ in HARMLESS):
                        harmless += 1
                    else:
                        faults += 1
                        print(f"NOT NOTICED  {label}")
            for content in rubbish(spec["kind"], data):
                tried += 1
                result = bench.judge(case, {name: content})  # an exception here is a fault too, and stops the run
                if result["outcome"] == "pass" and content != data:
                    faults += content in (b" ", b"hello")
    print(f"{tried} damaged outputs: {harmless} harmless changes accepted, {faults} faults not noticed")
    return faults


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--mutate", action="store_true", help="also change every value of every passing output (about a minute)")
    options = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        workbench = Bench(Path(folder))
        wrong = check_wording(workbench)
        if options.mutate:
            wrong += check_mutations(workbench)
    sys.exit(1 if wrong else 0)
