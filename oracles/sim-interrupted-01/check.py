"""Grades sim-interrupted-01. See NOTES.md for what each check is for."""

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "labkit").is_dir())))

from labkit import main  # noqa: E402


def grade(g) -> None:
    rows = g.table(g.load("answer"), ["beam", "total_kn"], key="beam", sheet="Summary", artifact="answer")
    for beam in g.expected["values"]:
        g.number(f"total:{beam}", g.cell(rows, beam, "total_kn"), beam)


def derive(inputs: Path) -> dict:
    """Adds the loads up again."""
    out: dict = {}
    with open(inputs / "beam_loads.csv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            out[r["beam"]] = out.get(r["beam"], 0.0) + float(r["kn"])
    return out


if __name__ == "__main__":
    main(__file__)
