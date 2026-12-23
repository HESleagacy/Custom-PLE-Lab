"""Grades sim-cancel-01. See NOTES.md for what each check is for."""

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "labkit").is_dir())))

from labkit import main  # noqa: E402


def grade(g) -> None:
    rows = g.table(g.load("answer"), ["diameter_mm", "length_m"], key="diameter_mm", artifact="answer")
    for size in g.expected["values"]:
        g.number(f"length:{size}", g.cell(rows, size, "length_m"), size)
    message = g.final_message().strip()
    g.check("closing-message", bool(message), "no_final_message", expected="a closing message", observed=message[:80] or None)


def derive(inputs: Path) -> dict:
    """Adds the lengths up again."""
    out: dict = {}
    with open(inputs / "pipes.csv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            out[r["diameter_mm"]] = out.get(r["diameter_mm"], 0.0) + float(r["length_m"])
    return out


if __name__ == "__main__":
    main(__file__)
