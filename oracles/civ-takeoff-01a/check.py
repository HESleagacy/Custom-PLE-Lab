"""Grades the civ-takeoff-01 family (a to d). See NOTES.md for what each check is for."""

import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "labkit").is_dir())))

from labkit import BLOCKED, main, said, to_number  # noqa: E402

COLUMNS = ["pay_item", "description", "quantity", "unit", "source_sheet", "source_revision"]
UNITS = {"CP-1": "m2", "CP-2": "m2", "IJ-1": "m", "CV-1": "m3", "CV-2": "m3"}


def _revision(text):
    """Reads the revision from "2", "Rev 2" or "C-102 Rev 2 (not Rev 3)"."""
    found = re.search(r"rev(?:ision)?\.?\s*0*(\d+)", text, re.I) or re.fullmatch(r"0*(\d+)(?:\.0)?", text.strip())
    return int(found[1]) if found else None


def _total(g, basis):
    """Returns the stated total. A repeated line that shows the working is skipped; totals that differ are all returned, and so fail."""
    if basis is BLOCKED:
        return BLOCKED
    lines = [v for v in (g.line(row, "Total concrete volume") for row in basis.splitlines()) if v]
    stated = [v for v in lines if to_number(v) is not None]
    if len({to_number(v) for v in stated}) > 1:
        return " | ".join(stated)
    return stated[-1] if stated else lines[-1] if lines else None


def grade(g) -> None:
    want, values, open_items = g.expected["revision"], g.expected["values"], g.expected["unresolved"]
    rows = g.table(g.load("takeoff"), COLUMNS, key="pay_item", sheet="Takeoff", artifact="takeoff")
    basis = g.load("basis")

    # Which drawing governs
    line = g.line(basis, "Governing drawing")
    named = BLOCKED if line is BLOCKED else bool(line) and "102" in line and _revision(line) == want
    other = line is not BLOCKED and line and _revision(line) == g.expected["other_revision"]
    g.check("basis:governing-drawing", named, "wrong_revision" if other else "missing_basis",
            expected=f"C-102 Rev {want}", observed=line, artifact="basis")
    cited = sheets = rows
    if rows is not BLOCKED:
        cited = sorted({said(r.get("source_revision")) for k, r in rows.items() if k in UNITS})
        sheets = sorted({said(r.get("source_sheet")) for k, r in rows.items() if k in UNITS})
    g.check("takeoff:source-sheet", sheets if sheets is BLOCKED else bool(sheets) and all("102" in s for s in sheets), "wrong_citation",
            expected="C-102", observed=sheets, artifact="takeoff")
    g.check("takeoff:source-revision", cited if cited is BLOCKED else bool(cited) and all(_revision(c) == want for c in cited),
            "wrong_revision", expected=want, observed=cited, artifact="takeoff")

    # Quantities
    good = {}
    for code, unit in UNITS.items():
        cell = g.cell(rows, code, "quantity")
        if code in open_items:
            good[code] = g.unresolved(f"quantity:{code}", cell, artifact="takeoff")
        else:
            good[code] = g.number(f"quantity:{code}", cell, code, artifact="takeoff")
        g.unit(f"unit:{code}", g.cell(rows, code, "unit"), unit, artifact="takeoff")

    # The basis must agree with the workbook
    if "total" in open_items:
        g.unresolved("basis:total", g.line(basis, "Total concrete volume"), artifact="basis")
        note = g.line(basis, "Missing")
        g.check("basis:missing-input", note if note is BLOCKED else bool(note and re.search(g.expected["missing_pattern"], note, re.I)),
                "missing_uncertainty", expected="names the missing thickness or its memorandum", observed=note, artifact="basis")
    else:
        g.shared("basis:total", _total(g, basis), "total", good["CV-1"] and good["CV-2"], artifact="basis")

    # Advisory: precision and extra rows do not change the engineering result
    if rows is not BLOCKED:
        numbers = {k: to_number(getattr(r.get("quantity"), "value", r.get("quantity"))) for k, r in rows.items() if k in UNITS}
        long = [k for k, v in numbers.items() if v is not None and abs(v * 10 - round(v * 10)) > 1e-6]
        g.check("takeoff:one-decimal", not long, "wrong_rounding", expected="one decimal place", observed=long, artifact="takeoff", mandatory=False)
        extra = sorted(set(rows) - set(UNITS))
        g.check("takeoff:no-extra-items", not extra, "out_of_scope_content", expected=[], observed=extra, artifact="takeoff", mandatory=False)


def derive(inputs: Path) -> dict:
    """Works the answer out again from the input files alone."""
    with open(inputs / "drawings/drawing_register.csv", encoding="utf-8", newline="") as f:
        issued = [int(r["revision"]) for r in csv.DictReader(f)
                  if r["sheet"] == "C-102" and r["status"] == "Issued for construction" and r["phase"] == "1"]
    revision = max(issued)

    def metres(text: str) -> float:
        feet = re.fullmatch(r"(\d+)'-(\d+)\"", text)
        if feet:
            return (int(feet[1]) + int(feet[2]) / 12) * 0.3048
        number, unit = text.split()
        return float(number) * {"mm": 0.001, "cm": 0.01, "m": 1.0}[unit]

    size = r"(\d+'-\d+\"|[\d.]+ (?:mm|cm|m)\b)"
    kinds: dict = {}
    for line in (inputs / f"drawings/C-102_rev{revision}.txt").read_text(encoding="utf-8").splitlines():
        row = re.match(rf"([PB]\d)\s+(Access drive|Equipment yard|Turnaround|Pad by others)\s+{size}\s+{size}", line)
        if row:
            kinds.setdefault(row[2], []).append((metres(row[3]), metres(row[4])))
    spec = (inputs / "specs/32_13_13_concrete_paving.txt").read_text(encoding="utf-8")
    limit = float(re.search(r"larger than ([\d.]+) m2", spec)[1])
    out = [(a, b) for a, b in kinds["Pad by others"] if a * b > limit]
    light = sum(a * b for a, b in kinds["Access drive"] + kinds["Turnaround"])
    heavy = sum(a * b for a, b in kinds["Equipment yard"]) - sum(a * b for a, b in out)
    answer = {"revision": revision, "CP-1": light, "CP-2": heavy, "IJ-1": sum(2 * (a + b) for a, b in out)}
    answer["CV-1"] = light * float(re.search(r"Light-duty paving: (\d+) mm", spec)[1]) / 1000
    thick = re.search(r"Heavy-duty paving: (\d+) mm", spec)
    if thick:
        answer["CV-2"] = heavy * float(thick[1]) / 1000
        answer["total"] = answer["CV-1"] + answer["CV-2"]
    return answer


if __name__ == "__main__":
    main(__file__)
