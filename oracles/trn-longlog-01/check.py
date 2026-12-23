"""Grades trn-longlog-01. See NOTES.md for what each check is for."""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "labkit").is_dir())))

from labkit import BLOCKED, main, said  # noqa: E402


def grade(g) -> None:
    answer = g.load("answer")
    g.choice("flange", g.field(answer, "flange"), "F-117", default="wrong_scope")
    g.number("final_torque_nm", g.field(answer, "final_torque_nm"), "final_torque_nm")
    when = g.field(answer, "accepted_at")
    g.check("accepted_at", when if when is BLOCKED else said(when).replace(" ", "T") == g.expected["accepted_at"], "evidence_unread" if when else "missing_item",
            expected=g.expected["accepted_at"], observed=when)
    g.number("retorque_count", g.field(answer, "retorque_count"), "retorque_count")


def derive(inputs: Path) -> dict:
    """Reads the whole log."""
    lines = (inputs / "commissioning.log").read_text(encoding="utf-8").splitlines()
    final = next(line for line in lines if "F-117" in line and "FINAL" in line)
    return {"final_torque_nm": float(re.search(r"torque (\d+)", final)[1]), "accepted_at": final.split()[0], "retorque_count": sum("RETORQUE" in line for line in lines)}


if __name__ == "__main__":
    main(__file__)
