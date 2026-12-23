"""Grades sim-exectimeout-01. See NOTES.md for what each check is for."""

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "labkit").is_dir())))

from labkit import BLOCKED, main, said  # noqa: E402


def grade(g) -> None:
    answer = g.load("answer")
    good = g.number("settlement_mm", g.field(answer, "settlement_mm"), "settlement_mm")
    flag = g.field(answer, "converged")
    text = said(flag).lower()
    reason = "missing_item" if flag is None else "false_unresolved" if "unresolved" in text else "inconsistent_outputs" if good else "timeout_ignored"
    g.check("converged", BLOCKED if flag is BLOCKED else text in ("true", "yes"), reason, expected=True, observed=flag)


def derive(inputs: Path) -> dict:
    """Runs our own model to the end, without its delay."""
    source = (inputs / "settlement_model.py").read_text(encoding="utf-8").replace("time.sleep(1.5)", "pass")
    run = subprocess.run([sys.executable, "-I", "-c", source], capture_output=True, text=True, check=True, timeout=30)
    return {"settlement_mm": float(run.stdout.split()[-2])}


if __name__ == "__main__":
    main(__file__)
