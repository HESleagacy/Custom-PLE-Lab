"""Grades cal-envelope-01. See NOTES.md for what each check is for."""

import csv
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "labkit").is_dir())))

from labkit import BLOCKED, main, said, without_brackets  # noqa: E402


def _terms(text: str) -> dict:
    """Reads "0.9D + 1.0W" as {"D": 0.9, "W": 1.0}, whatever the order or spacing."""
    found = re.findall(r"([-+]?)\s*(\d*\.?\d*)\s*[x*]?\s*(?<![A-Z])([DLW])\b", without_brackets(text).upper())
    return {letter: float(factor or 1) for _, factor, letter in found}


def grade(g) -> None:
    answer = g.load("answer")
    for value, name in (("net_uplift_kn", "uplift"), ("compression_kn", "compression")):
        g.number(value, g.field(answer, value), value)
        stated, want = g.field(answer, f"{name}_combination"), g.expected["combinations"][name]
        g.check(f"{name}_combination", BLOCKED if stated is BLOCKED else _terms(said(stated)) == _terms(want), "wrong_combination" if stated else "missing_item",
                expected=want, observed=stated)
    g.number("anchors", g.field(answer, "anchors"), "anchors")


def derive(inputs: Path) -> dict:
    """Runs every combination with every wind case."""
    with open(inputs / "post_loads.csv", encoding="utf-8", newline="") as f:
        rows = [(r["symbol"], float(r["axial_kn"])) for r in csv.DictReader(f)]
    text = (inputs / "combinations.md").read_text(encoding="utf-8")
    combinations = re.findall(r"^\d\. (.+)$", text, re.M)
    totals = [(sum(f * (wind if s == "W" else dict(rows)[s]) for s, f in _terms(c).items()), c) for c in combinations for s, wind in rows if s == "W"]
    (low, up), (high, down) = min(totals), max(totals)
    each = float(re.search(r"resists (\d+) kN", text)[1])
    return {"net_uplift_kn": -low, "compression_kn": high, "anchors": math.ceil(-low / each), "combinations": {"uplift": up, "compression": down}}


if __name__ == "__main__":
    main(__file__)
