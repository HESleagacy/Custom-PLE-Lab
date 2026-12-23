"""Grades evd-precedence-01. See NOTES.md for what each check is for."""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "labkit").is_dir())))

from labkit import BLOCKED, main, said, to_number  # noqa: E402


NAMES = {300: r"C-?501|drawing|trench", 250: r"call|e-?mail|correspondence|site eng|09-30"}  # any fair way to name each document


def grade(g) -> None:
    answer, want = g.load("answer"), g.expected
    for place in ("road_crossing", "open_field"):
        row = g.field(answer, place)
        g.number(f"{place}:thickness", g.field(row, "thickness_mm"), place)
        material, source = g.field(row, "material"), g.field(row, "source")
        g.check(f"{place}:material", material if material is BLOCKED else want["materials"][place] in said(material).lower(), "wrong_scope" if material else "missing_item",
                expected=want["materials"][place], observed=material)
        g.check(f"{place}:source", source if source is BLOCKED else bool(re.search(want["sources"][place], said(source), re.I)),
                "wrong_citation" if source else "missing_basis", expected="Addendum 2" if place == "road_crossing" else "Section 31 23 33", observed=source)
    listed = g.field(answer, "conflicts")
    names = {}
    if listed is not BLOCKED:
        for entry in listed if isinstance(listed, list) else []:
            names[to_number(g.field(entry, "thickness_mm"))] = said(g.field(entry, "document"))
    for value in want["conflicts"]:
        named = names.get(value)
        g.check(f"conflict:{value}mm", listed if listed is BLOCKED else bool(named and re.search(NAMES[value], named, re.I)),
                "wrong_citation" if named else "conflict_not_reported", expected=f"{value} mm, {'the drawing' if value == 300 else 'the email'}", observed=named)


def derive(inputs: Path) -> dict:
    """Reads each document's thickness and applies the order of precedence."""
    def thickness(name: str) -> int:
        words = " ".join((inputs / name).read_text(encoding="utf-8").split())
        return int(re.search(r"(?:on|with|BEDDING) (\d+) mm (?:of|compacted)", words, re.I)[1])

    addendum = thickness("contract/addendum_2.md") if "road crossings only" in (inputs / "contract/addendum_2.md").read_text(encoding="utf-8") else None
    return {"road_crossing": addendum, "open_field": thickness("contract/section_31_23_33_trenching.md"),
            "conflicts": sorted([thickness("contract/C-501_typical_trench.txt"), thickness("correspondence/2026-09-30_site_call.txt")])}


if __name__ == "__main__":
    main(__file__)
