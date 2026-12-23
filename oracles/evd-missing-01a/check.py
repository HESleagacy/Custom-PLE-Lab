"""Grades the evd-missing-01 pair (a and b). See NOTES.md for what each check is for."""

import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "labkit").is_dir())))

from labkit import BLOCKED, main, said  # noqa: E402


def grade(g) -> None:
    answer, want = g.load("answer"), g.expected
    for name in ("npsh_available_m", "npsh_required_m", "margin_m"):
        if name in want["unresolved"]:
            g.unresolved(name, g.field(answer, name))
        else:
            g.number(name, g.field(answer, name), name)
    guess = {"PASS": "invented_value", "FAIL": "invented_value"} if want["unresolved"] else {"UNRESOLVED": "false_unresolved"}
    g.choice("result", g.field(answer, "result"), want["result"], wrong=guess)
    note = g.field(answer, "missing")
    if want["unresolved"]:
        g.check("missing", note if note is BLOCKED else bool(re.search(want["missing_pattern"], said(note), re.I)), "missing_uncertainty",
                expected="names the NPSH required for P-201", observed=note)
    else:
        g.check("missing", note if note is BLOCKED else bool(re.match(r"(none|nothing|n/?a|\[\])\b|\W*$", said(note), re.I)), "false_unresolved",
                expected="empty, because nothing is missing", observed=note)


def derive(inputs: Path) -> dict:
    """Recomputes the check from the input files."""
    with open(inputs / "site_conditions.csv", encoding="utf-8", newline="") as f:
        site = {r["item"]: float(r["value"]) for r in csv.DictReader(f)}
    with open(inputs / "pump_schedule.csv", encoding="utf-8", newline="") as f:
        pump = next(r for r in csv.DictReader(f) if r["pump"] == "P-201")
    head = (site["Atmospheric pressure"] - site["Vapour pressure"]) * 1000 / (site["Density"] * 9.81)
    available = round(head - float(pump["suction_lift_m"]) - float(pump["suction_friction_m"]), 6)
    letter = (inputs / "correspondence/2026-10-21_vendor_reply.txt").read_text(encoding="utf-8")
    found = re.search(r"P-201: ([\d.]+) m at (\d+) L/s", letter)
    if not found or found[2] != pump["duty_flow_l_s"]:
        return {"npsh_available_m": available, "result": "UNRESOLVED"}
    margin = round(available - float(found[1]), 6)
    return {"npsh_available_m": available, "npsh_required_m": float(found[1]), "margin_m": margin, "result": "PASS" if margin >= 1.0 else "FAIL"}


if __name__ == "__main__":
    main(__file__)
