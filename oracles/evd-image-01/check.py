"""Grades evd-image-01. See NOTES.md for what each check is for."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "labkit").is_dir())))

from labkit import BLOCKED, main, said  # noqa: E402


def grade(g) -> None:
    answer = g.load("answer")
    read = [g.number(name, g.field(answer, name), name) for name in ("mh4_invert_m", "mh5_invert_m", "length_m", "slope_percent")]
    verdict = g.field(answer, "meets_minimum")
    text = said(verdict).lower()
    reason = "missing_item" if verdict is None else "false_unresolved" if "unresolved" in text else "inconsistent_outputs" if all(read) else "evidence_unread"
    g.check("meets_minimum", BLOCKED if verdict is BLOCKED else text in ("false", "no"), reason, expected=False, observed=verdict)


def derive(inputs: Path) -> dict:
    """The sketch has to be read by eye, so this takes its three numbers from expected.json and checks what follows from them."""
    values = json.loads((Path(__file__).with_name("expected.json")).read_text(encoding="utf-8"))["values"]
    upper, lower, length = (values[k]["value"] for k in ("mh4_invert_m", "mh5_invert_m", "length_m"))
    slope = round(100 * (upper - lower) / length, 6)
    return {"slope_percent": slope, "meets_minimum": slope >= 1.30}


if __name__ == "__main__":
    main(__file__)
