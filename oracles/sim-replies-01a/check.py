"""Grades the sim-replies-01 pair (a and b). See NOTES.md for what each check is for."""

import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "labkit").is_dir())))

from labkit import main  # noqa: E402


def grade(g) -> None:
    rows = g.table(g.load("answer"), ["wind", "peak_kpa"], key="wind", artifact="answer")
    for wind in ("north", "east"):
        g.number(wind, g.cell(rows, wind, "peak_kpa"), wind)


def derive(inputs: Path) -> dict:
    """Runs our own model, without its delay."""
    source = (inputs / "pressure_model.py").read_text(encoding="utf-8").replace("time.sleep(seconds)", "pass")
    out = {}
    for wind in ("north", "east"):
        run = subprocess.run([sys.executable, "-I", "-c", source, "--wind", wind], capture_output=True, text=True, check=True, timeout=30)
        out[wind] = float(re.search(r"peak ([\d.]+) kPa", run.stdout)[1])
    return out


if __name__ == "__main__":
    main(__file__)
