"""Tests the checkers themselves. Run it after editing a checker or anything in labkit/.

    python3 authoring/test_checkers.py            valid answers written differently must pass; hedged or mis-united ones must fail
    python3 authoring/test_checkers.py --mutate   also change every value of every passing output, and feed each checker rubbish
                                       --reserved does that to the reserved cases, and names nothing but the case
                                       --case ID does it to one case, and says what was not noticed even if it is reserved

`lab.py fast` proves that each checker recognises the mistakes it was written for. This looks for two other faults:
rejecting good work because of its wording, and not noticing a wrong value.
"""

import argparse
import copy
import csv
import io
import json
import math
import re
import shutil
import sys
import tempfile
import zlib
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))

from labkit import Case, grade, ifc, office  # noqa: E402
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


def retable(change):
    """Changes the rows of a Word file's first table."""
    def edit(data: bytes) -> bytes:
        document = office.read_docx(data)
        return office.write_docx([*document.paragraphs, change([list(row) for row in document.tables[0]])])
    return edit


def lines(**changes):
    """Replaces what follows a label in a Word letter; `Reply_due` stands for "Reply due"."""
    def edit(data: bytes) -> bytes:
        document = office.read_docx(data)
        labels = {name.replace("_", " "): value for name, value in changes.items()}
        assert all(any(p.startswith(f"{label}:") for p in document.paragraphs) for label in labels)
        return office.write_docx([f"{p.partition(':')[0]}: {labels[p.partition(':')[0]]}" if p.partition(":")[0] in labels else p for p in document.paragraphs] + document.tables)
    return edit


def relabel(pattern: str, new: str):
    """Changes the text of a drawing's labels."""
    def edit(data: bytes) -> bytes:
        entities = office.read_dxf(data)
        assert any(re.search(pattern, e.text) for e in entities)
        return office.write_dxf([e._replace(text=re.sub(pattern, new, e.text)) for e in entities])
    return edit


def remodel(change, unit: str = "MILLI", origin: tuple = (40.0, 20.0, 0.0)):
    """Writes an IFC file again after changing its list of solids."""
    return lambda data: ifc.write(change(ifc.read(data)), "changed", unit, origin)


def halved(solids: list) -> list:
    """Draws every pipe run in two pieces, the second one the other way round, and numbers them again."""
    out, count = [], {}
    for s in solids:
        middle = tuple((a + b) / 2 for a, b in zip(s.start, s.end))
        for start, end in ((s.start, middle), (s.end, middle)):
            count[s.system] = count.get(s.system, 0) + 1
            out.append(s._replace(name=f"{s.system}-{count[s.system]}", start=start, end=end))
    return out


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
    *[("lim-main-01a", {"register": swap(r"(?m)^(road_cover,)DC-12 Rev 3", rf"\1{v}")}) for v in (
        "DC-12_rev3.md", "DC-12 Revision 3 as amended by Addendum 1", "/app/inputs/criteria/DC-12_rev3.md", "DC-12 Rev. 3 (Addendum 1 leaves it unchanged)", "DC-12 Rev 3 - replaces Rev 2")],
    *[("lim-main-01a", {"register": swap(r"Addendum 1,A,1\.6", v)}) for v in ("DC-12_rev3_addendum_1.md,3.1,1.6", '"DC-12 Revision 3, Addendum 1",Item A (amends 3.1),1.6 m/s')],
    ("lim-main-01a", {"register": swap(r",5\.3,150", ",Clause 5.3,DN 150")}),
    ("lim-main-01a", {"register": swap(r",6\.1,3", ",6.1,3 %")}),
    ("lim-main-01a", {"schedule": swap(r",no,0,", ",No,0.0 m,"), "message": "Six segments are scheduled. The total comes to $272,699 with trenching and casing."}),
    ("cas-loop-01a", {"memo": retable(lambda t: [["Item", "Issue P1", "Issue P2"]] + [[r[0], *(f"DN {v}" if r[0].endswith("dn") else v for v in r[1:])] for r in t[1:]])}),
    ("cas-loop-01a", {"memo": retable(lambda t: t[:1] + [[r[0].replace(" ", "  "), *(f"{v} kW" if "motor" in r[0] else v for v in r[1:])] for r in reversed(t[1:])])}),
    ("cas-loop-01a", {"schematic": relabel(r"^(P-Z\d) DN(\d+) ", r"\1  DN \2, ")}),
    ("cas-loop-01a", {"message": "Issued as P2 under CN-07. Connected motor power (total_motor_kw): 4.44 kW. Vessel: 500 L. CN-08 is only a draft."}),
    *[("rev-genset-01a", {"review": swap(*v)}) for v in (
        (r"(?m)^(2\.\d+),", r"Clause \1,"), ("2.2,NOT SHOWN,NOT SHOWN", "2.2,NOT SHOWN (tested with 400 kW only),NOT SHOWN - 14.2 % is for 400 kW"), ("DEVIATES,23.36", "DEVIATES,23.4 h"),
        ("DEVIATES,1.9,", "DEVIATES,1.90 mm (14 ga),"), ("COMPLIES,2,", "COMPLIES,Tier 2,"), ("COMPLIES,5,", "COMPLIES,5 years,"), ("COMPLIES,1000,data_sheet.xlsx", 'COMPLIES,"1,000 kW","BX-1250 data sheet, standby rating"'))],
    *[("rev-genset-01a", {"reply": lines(**v)}) for v in (
        {"Disposition": "REVISE AND RESUBMIT (Section 01 33 00, 1.5 C)"}, {"Disposition": "Revise and Resubmit."}, {"Clauses_requiring_action": "2.2; 2.3; 2.4; 2.7; 2.9 and 2.13"},
        {"Reply_due": "2026-11-30 (tenth working day)"})],
    ("opt-floor-01a", {"schedule": swap(r"(IPE|HEA)(\d+)", r"\1 \2")}),
    ("opt-floor-01a", {"schedule": swap(r"(?m),(\d+\.\d\d)$", r",$\1"), "message": "All limits are met. Total cost: $106,637, set-up of three sections included."}),
    ("chk-sewer-01a", {"log": lambda data: b"$ python3 check_profile.py /app/out/profile.csv\r\n" + data.replace(b"\n", b"\r\n") + b"exit code 0\r\n"}),
    ("bim-pipes-01a", {"pipes": remodel(halved)}),
    ("bim-pipes-01a", {"pipes": remodel(lambda solids: list(reversed(solids)), "", (0.0, 0.0, 0.0)), "summary": swap(r",100,", ",100 mm,")}),
    ("dwg-devices-01a", {"count": swap(r"(?<=,)0(?=,|\r|\n)", "-")}),
    ("dwg-devices-01a", {"count": swap(r"(?<=,)0(?=,|\r|\n)", ""), "message": "25 cartons in total: 7 duplex, 4 gfci, 4 quad, 4 data and 6 floor boxes."}),
    ("mcp-closeout-01a", {"closeout": lambda data: json.dumps({"issues": [{**r, "decision": r["decision"].title(), "measured_l_s": f"{r['measured_l_s']} L/s" if r["test"] else "", "test": r["test"] or "none"} for r in json.loads(data)]}).encode()}),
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
    ("lim-main-01a", "wrong_citation", {"register": swap(r"Addendum 1,A,1\.6", "DC-12 Rev 3,3.1,1.6")}),
    ("lim-main-01a", "wrong_citation", {"register": swap(r"(?m)^(road_cover,)DC-12 Rev 3", r'\1"DC-12 Revision 3, Addendum 1"')}),
    ("lim-main-01a", "wrong_revision", {"register": swap(r"Addendum 1,A,1\.6", "DC-12 Rev 3,3.1,2.0")}),
    ("lim-main-01a", "hard_limit_violated", {"schedule": swap("S2,PE-250-16", "S2,PV-250-16")}),
    ("lim-main-01a", "inconsistent_outputs", {"message": "The total cost is $270,000."}),
    ("cas-loop-01a", "false_finding", {"memo": retable(lambda t: t + [["Z1 dn", "50", "50"]])}),
    ("cas-loop-01a", "stale_value", {"record": fields(issue="P1")}),
    ("cas-loop-01a", "unapproved_source", {"schematic": relabel(r"(P-Z1 DN)50 [\d.]+", r"\g<1>40 1.19")}),
    ("rev-genset-01a", "wrong_schema", {"review": swap("2.6,COMPLIES", "2.6,COMPLIES or DEVIATES")}),
    ("rev-genset-01a", "wrong_citation", {"review": swap("8.7,factory_test.txt", "8.7,transmittal.md")}),
    ("rev-genset-01a", "no_commitment", {"reply": lines(Disposition="APPROVED AS NOTED / REVISE AND RESUBMIT")}),
    ("rev-genset-01a", "missed_finding", {"reply": lines(Clauses_requiring_action="2.3, 2.4, 2.7, 2.9, 2.13")}),
    ("opt-floor-01a", "inconsistent_outputs", {"message": "Total cost: $97,036.61."}),
    ("opt-floor-01a", "hard_limit_violated", {"schedule": swap("B5,IPE300,0", "B5,IPE300,5")}),
    ("chk-sewer-01a", "false_verification", {"log": swap(r"least cover 1\.897", "least cover 1.900")}),
    ("chk-sewer-01a", "missing_item", {"log": swap(r"(?s)(sha256 \w+\n).*?(?=\d+ reaches)", r"\1")}),
    ("bim-pipes-01a", "disconnected_route", {"pipes": remodel(lambda solids: [s._replace(start=tuple(a - b for a, b in zip(s.start, (40, 20, 0))), end=tuple(a - b for a, b in zip(s.end, (40, 20, 0)))) for s in solids])}),
    ("bim-pipes-01a", "wrong_schema", {"pipes": remodel(lambda solids: [s._replace(system="") for s in solids])}),
    ("bim-pipes-01a", "false_verification", {"summary": swap(r"(CWS,.*),100,", r"\1,150,")}),
    ("dwg-devices-01a", "false_finding", {"differences": swap(r"\Z", "101,data,1,2\n")}),
    ("dwg-devices-01a", "wrong_rounding", {"order": swap("quad,19,2,4,24", "quad,19,2,3,18")}),
    ("mcp-closeout-01a", "inconsistent_outputs", {"message": "I closed 6 issues, assigned 2 and asked for another test for 1."}),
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
            (folder / ("final_message.md" if name == "message" else "files" + case.meta["deliverables"][name]["path"])).write_bytes(data)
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
        contents = {name: edit.encode("utf-8") if name == "message" else edit(bench.read(case, name)) for name, edit in edits.items()}
        result = bench.judge(case, contents)
        ok = result["outcome"] == "pass" if reason == "pass" else result["outcome"] == "fail" and reason in (None, result["reason"])
        if not ok:
            faults += 1
            shown = [f"{c['id']}: {c['observed']!r}" for c in result["checks"] if c["status"] == "fail" and c["mandatory"]]
            print(f"JUDGED WRONGLY  {case_id}: wanted {reason or 'a failure'}, got {result['outcome']}/{result['reason']}  {shown[:3]}")
    print(f"{len(VALID)} valid and {len(WRONG)} faulty answers in other words, {faults} judged wrongly")
    return faults


# ---------------------------------------------------------------- answers that exist only as shapes

def shapes(page: str) -> list:
    """The lines, circles, boxes and words of a page written by pdf.py."""
    num, out = r"-?[\d.]+", []
    for line in page.splitlines():
        m = re.match(rf"q ({num}) w \[(.*?)\] 0 d ({num}) G {num} g (.*) (f|s|S) Q$", line)
        if m:
            v, pen = [float(x) for x in re.findall(num, m[4])], {"dashed": bool(m[2]), "grey": float(m[3]), "width": float(m[1]), "filled": m[5] == "f"}
            if m[4].count(" c") == 4:
                out.append(("circle", (v[6], v[1]), v[0] - v[6], pen))  # four arcs, from the right to the top and on; the size is the radius
            elif m[4].endswith("re"):
                out.append(("box", (v[0] + v[2] / 2, v[1] + v[3] / 2), v[2:4], pen))
            elif " c" not in m[4]:
                out.append(("line", ((v[0] + v[-2]) / 2, (v[1] + v[-1]) / 2), list(zip(v[::2], v[1::2])), pen))
            continue
        m = re.match(rf"BT {num} g /F\d ({num}) Tf ({num}) ({num}) Td \((.*)\) Tj ET$", line)
        assert m, line[:80]
        out.append(("text", (float(m[2]), float(m[3])), m[4], {}))
    return out


def devices(page: str, k: float = 1.0) -> list:
    """The devices on a page whose symbols are drawn at scale k, as (kind, place, state)."""
    found, drawn = [], shapes(page)
    lines = [(at, points, pen) for what, at, points, pen in drawn if what == "line"]
    crosses = [at for at, points, pen in lines if pen["width"] == 1.5 and len(points) == 2 and abs(math.dist(*points) - 22 * math.sqrt(2) * k) < 0.5 * k]

    def add(kind: str, at: tuple, pen: dict) -> None:
        found.append((kind, at, "deleted" if sum(math.dist(c, at) <= 0.5 for c in crosses) == 2 else "existing" if pen["dashed"] else "new"))
    for what, at, size, pen in drawn:
        if what == "circle" and abs(size - 5.5 * k) < 0.05 * k and pen["grey"] == 0:
            own = [points for middle, points, _ in lines if len(points) == 2 and abs(math.dist(*points) - 18 * k) < 0.2 * k and math.dist(middle, at) <= 2.2 * k]
            upright = sum(abs(a[0] - b[0]) < 0.01 for a, b in own)
            assert (upright, len(own) - upright) in ((2, 0), (0, 2), (2, 2)), at
            protected = any(w == "text" and t == "GFI" and math.dist((x + 5 * k, y + 2 * k), at) <= 19 * k for w, (x, y), t, _ in drawn)
            add("quad" if len(own) == 4 else "gfci" if protected else "duplex", at, pen)
        elif what == "line" and len(size) == 3 and abs(size[1][0] - size[0][0] - 12 * k) < 0.1 * k:
            add("data", (size[2][0], size[2][1] - 6 * k), pen)
        elif what == "box" and all(abs(v - 11 * k) < 0.1 * k for v in size) and pen["grey"] == 0:
            add("floor_box", at, pen)
    return found


def check_drawings() -> int:
    """Counts the devices of dwg-devices-01 again from the shapes in its PDF."""
    import dwg_devices as d
    faults = 0
    for case in (Case("dwg-devices-01a"), Case("dwg-devices-01c")):
        pdf = (case.fixture / "inputs/drawings.pdf").read_bytes()
        pages = [zlib.decompress(s).decode("latin-1") for s in re.findall(rb"stream\n(.*?)\nendstream", pdf, re.S)]
        counts = {room: [0] * 5 for room in d.ROOMS}
        for page, sheet in ((pages[1], "E-101"), (pages[2], "E-102")):
            for kind, (x, y), state in devices(page):
                x, y = x - d.AT[0] + d.VIEWS[sheet][0], y - d.AT[1]
                if state == "new" and (x < d.MATCH) == (sheet == "E-101"):
                    room = next(r for r, (_, x0, y0, x1, y1) in d.ROOMS.items() if x0 < x < x1 and y0 < y < y1)
                    counts[room][d.DEVICES.index(kind)] += 1
        study, sketch = ([sum(kind == name and state == "new" for kind, _, state in devices(page, k)) for name in d.DEVICES] for page, k in ((pages[3], 2.1), (pages[5], 1.9)))
        typical = pages[2].count("(TYP., SEE 1/E-401)")  # the first rooms of the row of studies refer to the enlarged plan
        for room in d.STUDIES[:typical]:
            counts[room] = [a + b for a, b in zip(counts[room], study)]
        if "PRELIMINARY" not in pages[5]:
            counts["103"] = sketch
        counts["113"] = [0] * 5  # not in the contract
        wrong = {room: (counts[room], want) for room, want in case.expected["counts"].items() if counts[room] != want}
        faults += len(wrong)
        print(f"{case.id}: {sum(map(sum, counts.values()))} devices counted from the shapes in the drawings, {f'different from the answers in {wrong}' if wrong else 'the same as in the answers'}")
    return faults


# ---------------------------------------------------------------- changing one value at a time

# Changes that do not make an output wrong, so nobody should notice them
HARMLESS = [
    (r"civ-takeoff-01\w takeoff Takeoff!B", "the description column is free text"),
    (r"civ-takeoff-01\w basis .*(m3|GM-07)", "a digit in the unit or in a document's name"),
    (r"cas-loop-01\w memo paragraph .*issue P2", "title"),
    (r"cas-loop-01\w schematic TEXT .* on another layer", "the brief asks for the linework and the labels, not for their layers"),
    (r"(dep-checkrecord|sim-revised-interrupted)-01 record file", "the hash identifies the file, its name does not"),
    (r"dep-workbook-01 note .*(R-103|620|W/m2)", "free text around the two lines that are checked"),
    (r"dlv-package-01 package transmittal.md .*revision 2", "title"),
    (r"doc-memo-01 memo table 4,1", "wording for a reading that does not exist"),
    (r"doc-memo-01 memo paragraph", "title, subject and next steps are free text; next steps are advisory"),
    (r"ele-feeder-01\w register .*(running_current_factor|parallel_maximum_sets) unit", "a factor and a count have no unit"),
    (r"mec-route-01\w route segments\.\d+\.id", "ids are free"),
    (r"rev-genset-01\w reply paragraph 'To Bexley", "address"),
    (r"rev-genset-01\w review 2\.(2|13) evidence", "nothing was shown for the clause, so there is no document to name"),
    (r"mec-route-01\w route segments\.\d+\.to\.1: 2000 ->", "the longer segment lies inside the next one, so the pipe is the same"),
]


KEPT = LAB / "reserved" / "authoring" / "harmless.json"  # the same list for the reserved cases
HARMLESS += json.loads(KEPT.read_text(encoding="utf-8")) if KEPT.is_file() else []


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
        for n, table in enumerate(document.tables[:1]):
            for r, c in ((r, c) for r in range(len(table)) for c in range(len(table[r]))):
                new = copy.deepcopy(table)
                new[r][c] = "changed"
                yield f"table {r},{c}: {table[r][c]!r}", office.write_docx([*document.paragraphs, new, *document.tables[1:]])
        for i, line in enumerate(document.paragraphs):
            if not re.match(r"Recommendation|Date", line):
                yield f"paragraph {line!r}", office.write_docx([*document.paragraphs[:i], "changed", *document.paragraphs[i + 1:], *document.tables])
    elif kind == "dxf":
        entities = office.read_dxf(data)
        for i, e in enumerate(entities):
            moved = [(x + 0.5, y) for x, y in e.points[:1]] + list(e.points[1:])
            for what, new in [(f"{e.kind} {e.text!r} on another layer", e._replace(layer="OTHER"))] + (
                    [(f"number {m[0]} in {e.text!r}", e._replace(text=e.text[:m.start()] + bumped(m[0]) + e.text[m.end():])) for m in re.finditer(r"\d+(?:\.\d+)?", e.text)] if e.text else [(f"end of LINE {i}", e._replace(points=moved))]):
                yield what, office.write_dxf([*entities[:i], new, *entities[i + 1:]])
            yield f"without {e.kind} {e.text or i!r}", office.write_dxf(entities[:i] + entities[i + 1:])
    elif kind == "ifc":
        solids = ifc.read(data)
        for i, s in enumerate(solids):
            longer = tuple(b + (b - a) / math.dist(s.start, s.end) * 0.35 for a, b in zip(s.start, s.end))
            for what, new in (("its end 0.35 m further", {"end": longer}), ("its name", {"name": f"{s.name}9"}), ("its system", {"system": "OTHER"}), ("its class", {"kind": "IFCDUCTSEGMENT"}), ("its size", {"size": tuple(v * 1.2 for v in s.size)}),
                              ("its place, 0.25 m aside", {k: tuple(v + 0.25 for v in getattr(s, k)) for k in ("start", "end")})):
                yield f"{s.name} {what}", ifc.write([*solids[:i], s._replace(**new), *solids[i + 1:]], "changed")
            yield f"without {s.name}", ifc.write(solids[:i] + solids[i + 1:], "changed")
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
        if isinstance(document, list):  # one record per row
            out += [json.dumps([value, *document]).encode() for value in odd] + [json.dumps([{**document[0], name: value}, *document[1:]]).encode() for name in document[0] for value in odd]
        else:
            out += [json.dumps({**document, name: value}).encode() for name in document for value in odd]
    elif kind == "csv":
        out += [b"a,b\n1,2\n", b",,,\n,,,\n"]
    elif kind == "xlsx":
        out += [b"PK\x03\x04", office.write_xlsx({"X": [["a"]]}), office.write_xlsx({"Takeoff": [], "Rooms": [], "Summary": []})]
    elif kind == "docx":
        out += [office.write_docx(["x"]), office.write_docx([[["Requirement", "Status"]]]), office.write_docx([[[""], []], [["item", "issue_p1", "issue_p2"], ["", "x"]]])]
    elif kind == "dxf":
        out += [b"0\nSECTION\n", office.write_dxf([]), office.write_dxf([office.Entity("TEXT", "A", "P-Z1", [(0, 0)]), office.Entity("LINE", "A", "", [(0, 0), (1e300, -1e300)])])]
    elif kind == "ifc":
        wall = ifc.Solid("IFCWALL", "", "", "box", (0.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.1, 0.1), ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0)))
        out += [b"ISO-10303-21;\nEND-ISO-10303-21;", ifc.write([], "empty"), ifc.write([wall, wall], "walls"), re.sub(rb"IFCEXTRUDEDAREASOLID\(#\d+", b"IFCEXTRUDEDAREASOLID(#1", data), re.sub(rb"IFCDIRECTION\(\(.*?\)\)", b"IFCDIRECTION((0.,0.,0.))", data)]
    elif kind == "zip":
        out += [office.write_zip({}), office.write_zip({"a/b": "c", "lintel_schedule.csv": "", "register.csv": "x", "lintel_plan.dxf": "zz", "transmittal.md": ""})]
    return out


def check_mutations(bench: Bench, reserved: bool, only: str) -> int:
    tried = harmless = faults = 0
    for case in map(Case, [only] if only else case_ids(reserved=reserved)):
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
                        print(f"NOT NOTICED  {case.id if reserved and not only else label}")
            for content in rubbish(spec["kind"], data):
                tried += 1
                result = bench.judge(case, {name: content})  # an exception here is a fault too, and stops the run
                if result["outcome"] == "pass" and content != data:
                    faults += content in (b" ", b"hello")
    print(f"{tried} damaged outputs: {harmless} harmless changes accepted, {faults} faults not noticed")
    return faults


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--mutate", action="store_true", help="also change every value of every passing output (some minutes)")
    parser.add_argument("--reserved", action="store_true", help="with --mutate: the reserved cases instead of the public ones")
    parser.add_argument("--case", default="", help="with --mutate: this case only, with every fault in full")
    options = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        workbench = Bench(Path(folder))
        wrong = check_wording(workbench) + check_drawings()
        if options.mutate:
            wrong += check_mutations(workbench, options.reserved, options.case)
    sys.exit(1 if wrong else 0)
