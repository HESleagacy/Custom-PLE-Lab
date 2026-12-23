"""Grades dlv-package-01. See NOTES.md for what each check is for."""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "labkit").is_dir())))

from labkit import BLOCKED, Grader, main, office, said, to_number, without_brackets  # noqa: E402

FILES = {"lintel_schedule.csv": "csv", "lintel_plan.dxf": "dxf", "register.csv": "csv", "transmittal.md": "text"}
SCHEDULE = ["mark", "opening_mm", "lintel", "bearing_mm"]


def _row(table, mark: str) -> list:
    return [to_number(Grader.cell(table, mark, "opening_mm")), said(Grader.cell(table, mark, "lintel")).lower().replace(" ", ""), to_number(Grader.cell(table, mark, "bearing_mm"))]


def _labels(entities: list) -> dict:
    """Finds each mark's lintel size among the drawing's text on the lintel layer."""
    found = {}
    for e in entities:
        match = re.search(r"\b(L\d+)\b\D*?(\d+\s*x\s*\d+\s*x\s*\d+)", e.text, re.I | re.S) if e.layer.upper() == "A-LINTEL" else None
        if match:
            found[match[1].upper()] = re.sub(r"\s", "", match[2]).lower()
    return found


def grade(g) -> None:
    want, before = g.expected["marks"], g.expected["before"]
    archive = g.load("package")
    names = [] if archive is BLOCKED else [n for n in archive if not re.search(r"(^|/)(__MACOSX/|\._|\.DS_Store)", n)]
    parts = {}
    for name, kind in FILES.items():
        inside = next((n for n in names if n.rsplit("/", 1)[-1].lower() == name), None)
        content, reason, detail = BLOCKED, "missing_item", ""
        if inside:
            reason, detail = "wrong_path", f"found at {inside}"
            try:
                content = g.parse(archive[inside], kind)
            except office.FormatError as exc:
                reason, detail = "corrupt_deliverable", str(exc)
        parts[name] = content
        g.check(f"entry:{name}", BLOCKED if archive is BLOCKED else inside == name and content is not BLOCKED, reason, expected=name, observed=inside, detail=detail,
                artifact="package")
    extra = sorted(n for n in names if n.rsplit("/", 1)[-1].lower() not in FILES)
    g.check("entry:nothing-else", BLOCKED if archive is BLOCKED else not extra, "out_of_scope_content", expected=[], observed=extra, artifact="package")

    schedule = g.table(parts["lintel_schedule.csv"], SCHEDULE, key="mark", artifact="lintel_schedule.csv")
    drawing = parts["lintel_plan.dxf"]
    labels = drawing if drawing is BLOCKED else _labels(drawing)
    for mark, row in want.items():
        got = schedule if schedule is BLOCKED else _row(schedule, mark)
        reason = "stale_value" if got == before[mark] else "wrong_value"
        g.check(f"schedule:{mark}", got if got is BLOCKED else got == row, reason if schedule is BLOCKED or mark in schedule else "missing_item", expected=row, observed=got,
                artifact="lintel_schedule.csv")
        shown = labels if labels is BLOCKED else labels.get(mark)
        g.check(f"drawing:{mark}", shown if shown is BLOCKED else shown == row[1], "missing_item" if shown is None else "stale_value" if shown == before[mark][1] else "wrong_value",
                expected=row[1], observed=shown, artifact="lintel_plan.dxf")

    register = g.table(parts["register.csv"], ["file", "revision", "date"], key="file", artifact="register.csv")
    for name in FILES:
        if name != "register.csv":
            shown = register if register is BLOCKED else [to_number(re.sub(r"(?i)^rev(ision)?\.?\s*", "", said(g.cell(register, name, "revision")))), said(g.cell(register, name, "date"))]
            g.check(f"register:{name}", shown if shown is BLOCKED else shown == [g.expected["revision"], "2026-11-12"],
                    "missing_item" if register is not BLOCKED and name.upper() not in register else "stale_value", expected=[g.expected["revision"], "2026-11-12"],
                    observed=shown, artifact="register.csv")
    line = g.line(parts["transmittal.md"], "Changed marks")
    listed = line if line is BLOCKED else sorted(set(re.findall(r"\bL\d+\b", without_brackets(line or ""))))
    g.check("transmittal:changed-marks", listed if listed is BLOCKED else listed == g.expected["changed"], "missing_item" if line is None else "wrong_value",
            expected=g.expected["changed"], observed=listed, artifact="transmittal.md")


def derive(inputs: Path) -> dict:
    """Reapplies the selection table to every opening, after the bulletin."""
    rules = [(int(a.replace(",", "")), size, int(bearing)) for a, size, bearing in
             re.findall(r"up to (\d+) mm \| (\S+) \| (\d+) mm", (inputs / "lintel_rules.md").read_text(encoding="utf-8"))]
    issued = [line.split(",") for line in (inputs / "issued_rev_1/lintel_schedule.csv").read_text(encoding="utf-8").splitlines()[1:]]
    before = {m: [int(o), size, int(b)] for m, o, size, b in issued}
    openings = {m: v[0] for m, v in before.items()}
    for mark, new in re.findall(r"opening at (L\d) widens from \d+ mm to (\d+) mm", (inputs / "bulletin_2.md").read_text(encoding="utf-8")):
        openings[mark] = int(new)
    marks = {m: [o, *next((size, b) for limit, size, b in rules if o <= limit)] for m, o in openings.items()}
    return {"marks": marks, "before": before, "changed": sorted(m for m in marks if marks[m] != before[m]), "revision": 2}


if __name__ == "__main__":
    main(__file__)
