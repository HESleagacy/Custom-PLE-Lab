"""Grades cal-rounding-01. See NOTES.md for what each check is for."""

import csv
import math
import sys
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "labkit").is_dir())))

from labkit import main  # noqa: E402


def grade(g) -> None:
    answer = g.load("answer")
    for name in ("sticks_cut", "sticks_ordered", "cost_usd"):
        g.number(name, g.field(answer, name), name)


def derive(inputs: Path) -> dict:
    """Counts sticks in whole millimetres, so no rounding error can add one."""
    with open(inputs / "conduit_runs.csv", encoding="utf-8", newline="") as f:
        runs = [round(float(r["length"]) * (1000 if r["unit"] == "m" else 1)) for r in csv.DictReader(f)]
    cut = sum(-(-run // 3000) for run in runs)
    ordered = math.ceil(cut * 105 / 100)
    return {"sticks_cut": cut, "sticks_ordered": ordered, "cost_usd": ordered * 1420 / 100}


if __name__ == "__main__":
    main(__file__)
