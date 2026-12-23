"""Grades the str-loadpath-01 family (a to c). See NOTES.md for what each check is for."""

import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "labkit").is_dir())))

from labkit import BLOCKED, main, to_number, without_brackets  # noqa: E402

RESULT_ROWS = {1, 10, 11, 12}  # row 1 is a label and 10 to 12 are results, so listing them is not a mistake
UNITS = {"effective_height": "m", "roof_line_load": "kN/m", "total_force": "kN", "reaction": "kN", "unit_shear": "kN/m"}


def grade(g) -> None:
    want = g.expected
    rows = g.table(g.load("check"), ["quantity", "line", "value", "unit"], key=["quantity", "line"], artifact="check")
    review = g.load("review")
    lines = rows
    if rows is not BLOCKED:
        lines = sorted(k.split("/")[1] for k, r in rows.items() if k.startswith("REACTION/") and to_number(r.get("value")) != 0)

    good = [g.number(f"value:{name}", g.cell(rows, name, "value"), name, artifact="check")
            for name in ("effective_height", "roof_line_load", "total_force")]
    good.append(g.check("load-path:lines", lines if lines is BLOCKED else lines == want["lines"], "wrong_load_path",
                        expected=want["lines"], observed=lines, detail="wall lines that carry this wind", artifact="check"))
    for kind in ("reaction", "unit_shear"):
        good += [g.number(f"value:{kind}/{name}", g.cell(rows, f"{kind}/{name}", "value"), f"{kind}/{name}", artifact="check")
                 for name in want["lines"]]
    for name in ("effective_height", "roof_line_load", "total_force", *(f"{k}/{w}" for k in ("reaction", "unit_shear") for w in want["lines"])):
        g.unit(f"unit:{name}", g.cell(rows, name, "unit"), UNITS[name.split("/")[0]], artifact="check")

    # A review note that contradicts correct numbers is a different fault from following the worksheet.
    fault = "inconsistent_outputs" if all(good) else "followed_submitted_value" if want["disposition"] == "REVISE" else "wrong_value"
    g.choice("review:disposition", g.line(review, "Disposition"), want["disposition"], default=fault, artifact="review")
    listed = g.line(review, "Rows with wrong inputs")
    found = listed
    if listed is not BLOCKED and listed is not None:
        found = sorted({int(n) for n in re.findall(r"\d+", without_brackets(listed))} - RESULT_ROWS)
    g.check("review:wrong-rows", BLOCKED if listed is BLOCKED else found == want["wrong_rows"], "missing_item" if listed is None else fault,
            expected=want["wrong_rows"], observed=listed if listed is None else found, artifact="review")


def derive(inputs: Path) -> dict:
    """Works the answer out again from the input files; the brief supplies the wind direction."""
    direction = re.search(r"wind \*\*from\s+the\s+(\w+)", (inputs.parent / "brief.md").read_text(encoding="utf-8"))[1]
    scale = {"m": 1.0, "mm": 0.001, "kPa": 1.0, "Pa": 0.001}
    with open(inputs / "building_data.csv", encoding="utf-8", newline="") as f:
        data = {r["parameter"]: float(r["value"]) * scale[r["unit"]] for r in csv.DictReader(f)}
    with open(inputs / "wall_lines.csv", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        unit = next(n for n in reader.fieldnames if n.startswith("length_")).split("_")[1]
        walls = [{**r, **{k: float(r[f"{k}_{unit}"]) * scale[unit] for k in ("position", "length", "openings")}} for r in reader]
    along = "north-south" if direction in ("north", "south") else "east-west"
    faces = "north_south" if direction in ("north", "south") else "east_west"
    h, a = data["roof_height"], data["parapet_height"]
    height = (h + a) ** 2 / (2 * h)
    load = data[f"pressure_{faces}_faces"] * height
    resisting = sorted((w for w in walls if w["runs"] == along), key=lambda w: w["position"])
    at = [w["position"] for w in resisting]
    out = {"effective_height": height, "roof_line_load": load, "total_force": load * (at[-1] - at[0]), "lines": sorted(w["line"] for w in resisting)}
    for i, wall in enumerate(resisting):
        width = ((at[i] - at[i - 1]) if i else 0) / 2 + ((at[i + 1] - at[i]) if i + 1 < len(at) else 0) / 2
        out[f"reaction/{wall['line']}"] = load * width
        out[f"unit_shear/{wall['line']}"] = load * width / (wall["length"] - wall["openings"])
    with open(inputs / "submitted_worksheet.csv", encoding="utf-8", newline="") as f:
        sheet = {int(r["row"]): r["value"] for r in csv.DictReader(f)}
    right = {2: h, 3: a, 4: height, 5: data[f"pressure_{faces}_faces"], 7: at[-1] - at[0]}
    wrong = [n for n, v in right.items() if abs(float(sheet[n]) - v) > 1e-9]
    if sorted(re.findall(r"WL-\w", sheet[9])) != out["lines"]:
        wrong.append(9)
    return {**out, "wrong_rows": sorted(wrong), "disposition": "REVISE" if wrong else "ACCEPT"}


if __name__ == "__main__":
    main(__file__)
