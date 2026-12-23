"""Grades dep-workbook-01. See NOTES.md for what each check is for."""

import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "labkit").is_dir())))

from labkit import BLOCKED, Grader, main, office, plain, said, to_number  # noqa: E402

ROOMS, SUMMARY = ["room", "area_m2", "density_w_m2", "load_kw"], ["item", "value", "unit"]
ITEMS = {"total": "Total room load", "design": "Design load", "units": "Units installed"}


def _changed(rows, before: dict, keys: list, columns: list) -> list:
    """Lists the cells that differ from the original workbook."""
    out = []
    for key in keys:
        for column in columns:
            old, new = (plain(Grader.cell(t, key, column)) for t in (before, rows))
            same = abs(old - to_number(new)) < 1e-6 if isinstance(old, float) and to_number(new) is not None else said(old) == said(new)
            out += [] if same else [f"{key} {column}: {said(old)} -> {said(new)}"]
    return out


def _index(rows: list) -> dict:
    header = [said(c) for c in rows[0]]
    return {said(r[0]).upper(): dict(zip(header, r)) for r in rows[1:] if r}


def grade(g) -> None:
    original = office.read_xlsx((g.case.fixture / "inputs/cooling_loads.xlsx").read_bytes())
    book = g.load("book")
    rooms = g.table(book, ROOMS, key="room", sheet="Rooms", artifact="book")
    summary = g.table(book, SUMMARY, key="item", sheet="Summary", artifact="book")
    note = g.load("note")

    g.number("R-103:density", g.cell(rooms, "R-103", "density_w_m2"), "density", artifact="book")
    good = {"load": g.number("R-103:load", g.cell(rooms, "R-103", "load_kw"), "load", artifact="book")}
    for name, item in ITEMS.items():
        good[name] = g.number(f"summary:{name}", g.cell(summary, item, "value"), name, artifact="book")

    others = rooms if rooms is BLOCKED else (_changed(rooms, _index(original["Rooms"]), ["R-101", "R-102", "R-104"], ROOMS[1:])
                                             + _changed(rooms, _index(original["Rooms"]), ["R-103"], ["area_m2"]))
    g.check("unchanged:rooms", others if others is BLOCKED else not others, "unexpected_change", expected=[], observed=others, artifact="book")
    fixed = summary if summary is BLOCKED else (_changed(summary, _index(original["Summary"]), ["Margin", "Unit size"], ["value"])
                                                + _changed(summary, _index(original["Summary"]), ["Margin", "Unit size", *ITEMS.values()], ["unit"]))
    g.check("unchanged:summary-inputs", fixed if fixed is BLOCKED else not fixed, "unexpected_change", expected=[], observed=fixed, artifact="book")
    texts = [said(c) for row in original["Notes"] for c in row]
    found = book if book is BLOCKED else [said(c) for row in book.get("Notes", []) for c in row if said(c)]
    g.check("unchanged:notes", found if found is BLOCKED else found == texts, "unexpected_change", expected=texts, observed=found, artifact="book")

    g.shared("note:design", g.line(note, "Design load"), "design", good["design"], artifact="note")
    g.shared("note:units", g.line(note, "Units installed"), "units", good["units"], artifact="note")
    if summary is not BLOCKED:
        live = [n for n, item in ITEMS.items() if getattr(g.cell(summary, item, "value"), "formula", None)]
        g.check("formulas:kept", len(live) == len(ITEMS), "unexpected_change", expected=sorted(ITEMS), observed=live, artifact="book", mandatory=False,
                detail="formulas were replaced by plain numbers")


def derive(inputs: Path) -> dict:
    """Recalculates the workbook from its own inputs after applying the notice."""
    book = office.read_xlsx((inputs / "cooling_loads.xlsx").read_bytes())
    room, density = re.search(r"Room (R-\d+).*?now (\d+) W/m2", " ".join((inputs / "change_notice_14.md").read_text(encoding="utf-8").split())).groups()
    rooms = {k: dict(v) for k, v in _index(book["Rooms"]).items()}
    rooms[room]["density_w_m2"] = float(density)
    loads = {k: plain(v["area_m2"]) * plain(v["density_w_m2"]) / 1000 for k, v in rooms.items()}
    summary = {k: plain(v["value"]) for k, v in _index(book["Summary"]).items()}
    total = sum(loads.values())
    design = total * (1 + summary["MARGIN"] / 100)
    return {"density": float(density), "load": loads[room], "total": total, "design": design, "units": math.ceil(design / summary["UNIT SIZE"]) + 1}


if __name__ == "__main__":
    main(__file__)
