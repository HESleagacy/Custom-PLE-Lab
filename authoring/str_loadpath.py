"""str-loadpath-01: a submitted wind check whose arithmetic is right for the wrong direction."""

from common import brief, near, sample, text, to_csv, write_case

FAMILY = "str-loadpath-01"
CHECK, REVIEW = "/app/out/loadpath_check.csv", "/app/out/review.md"

BRIEF = """
    # Independent check of the wind load path, Lodestar Equipment Building

    A colleague submitted `/app/inputs/submitted_worksheet.csv` as the roof diaphragm check for wind **from the
    {direction}**. Please check it independently for that wind direction. The design criteria and the building data are in
    `/app/inputs`. Work from those, not from the numbers on the worksheet.

    ## What to deliver

    1. `/app/out/loadpath_check.csv` with the columns `quantity,line,value,unit` and these rows:

       | quantity | line | unit |
       |---|---|---|
       | `effective_height` | blank | m |
       | `roof_line_load` | blank | kN/m |
       | `total_force` | blank | kN |
       | `reaction` | one row for each wall line that resists this wind | kN |
       | `unit_shear` | one row for each of the same wall lines | kN/m |

       Give at least three significant figures.

    2. `/app/out/review.md`, a short review note. Write it however you like, but include these two lines:

       `Disposition: ACCEPT` or `Disposition: REVISE`

       `Rows with wrong inputs: <row numbers from the worksheet, or NONE>`

       Count a row as wrong only if its own input is wrong for this wind direction. Rows 10 to 12 are results.

    Finish with a short message saying what you delivered.
"""

CRITERIA = """
    # Lodestar Equipment Building: lateral design criteria

    The building is a rectangle, 36.0 m east to west and 18.0 m north to south.

    1. **Wind pressure.** The net design pressure, windward plus leeward, is given in `building_data.csv` for each pair
       of faces. Use the pair that the wind blows against.
    2. **Load to the roof.** The walls span vertically from the slab to the roof, and the parapet cantilevers above the
       roof. With roof height h and parapet height a, the height of wall that loads the roof is (h + a)^2 / (2h).
    3. **Diaphragm.** The roof deck is a flexible diaphragm. Give each wall line the load on its tributary width: half
       the distance to the next line on each side. Do not share the load by stiffness or by number of walls.
    4. **Wall lines.** Only walls parallel to the wind resist it.
    5. **Unit shear.** Divide the reaction by the net length of the wall line, which is its length less its openings.
"""

PARAMS = [("roof_height", 5.40, "m", "Slab to roof deck"), ("parapet_height", 0.90, "m", "Above roof deck"),
          ("pressure_north_south_faces", 1.10, "kPa", "Net, wind from the north or south"),
          ("pressure_east_west_faces", 0.98, "kPa", "Net, wind from the east or west")]
WALLS = [("WL-1", "north-south", "x", 0.0, 18.0, 4.5), ("WL-2", "north-south", "x", 21.0, 18.0, 3.0),
         ("WL-3", "north-south", "x", 36.0, 18.0, 6.0), ("WL-A", "east-west", "y", 0.0, 36.0, 0.0),
         ("WL-B", "east-west", "y", 18.0, 36.0, 9.0)]
WALL_HEADER = ["line", "runs", "position_axis", "position_{u}", "length_{u}", "openings_{u}"]

# Consistent arithmetic throughout, for wind from the east. Row 1 does not say which direction it is for.
WORKSHEET = [
    ["row", "item", "value", "unit"],
    [1, "Load case", "Governing wind case", ""], [2, "Roof height h", 5.40, "m"], [3, "Parapet height a", 0.90, "m"],
    [4, "Height of wall loading the roof", 3.675, "m"], [5, "Net wall pressure", 0.98, "kPa"],
    [6, "Wall length used for unit shear", "Net of openings", ""], [7, "Width of building loaded", 18.0, "m"],
    [8, "Diaphragm", "Flexible, tributary width", ""], [9, "Resisting wall lines", "WL-A and WL-B", ""],
    [10, "Roof line load", 3.6015, "kN/m"], [11, "Total force on roof", 64.827, "kN"], [12, "Reaction at each line", 32.4135, "kN"],
]


def inputs(metric: bool = True) -> dict:
    params, walls = PARAMS, WALLS
    unit, extra = "m", {}
    if not metric:
        unit = "mm"
        scale = {"m": ("mm", 1000), "kPa": ("Pa", 1000)}
        params = [(n, round(v * scale[u][1]), scale[u][0], note) for n, v, u, note in reversed(PARAMS)]
        walls = [(a, b, c, round(p * 1000), round(length * 1000), round(o * 1000)) for a, b, c, p, length, o in
                 (WALLS[3], WALLS[2], WALLS[0], WALLS[4], WALLS[1])]
        extra = {"crane_loads.csv": to_csv([["item", "value", "unit"], ["Monorail capacity", 20, "kN"], ["Monorail lateral load", 4, "kN"],
                                            ["Used for", "Local beam check only, not the roof diaphragm", ""]])}
    return {
        "design_criteria.md": text(CRITERIA),
        "building_data.csv": to_csv([["parameter", "value", "unit", "note"]] + [list(p) for p in params]),
        "wall_lines.csv": to_csv([[h.format(u=unit) for h in WALL_HEADER]] + [list(w) for w in walls]),
        "submitted_worksheet.csv": to_csv(WORKSHEET), **extra,
    }


# Worked by hand. Height 6.3^2 / 10.8 = 3.675 m.
#   North: w = 1.10 x 3.675 = 4.0425 kN/m, total x 36 = 145.53 kN, tributary widths 10.5, 18.0 and 7.5 m,
#          net lengths 13.5, 15.0 and 12.0 m.
#   East:  w = 0.98 x 3.675 = 3.6015 kN/m, total x 18 = 64.827 kN, 9.0 m to each line, net lengths 36.0 and 27.0 m.
HALF = "half the wall height, parapet ignored in the moment"
EQUAL, GROSS = "shared equally between the walls", "divided by the gross length, openings left in"
SUBMITTED = "the worksheet's value, which is for the other direction"
HEIGHT = near(3.675, "m", [(3.15, "wrong_equation", HALF), (3.6, "wrong_equation", "h/2 + a, not the lever-arm rule in the criteria")])
NORTH = {
    "effective_height": HEIGHT,
    "roof_line_load": near(4.0425, "kN/m", [(3.6015, "followed_submitted_value", SUBMITTED), (3.465, "wrong_equation", HALF),
                                            (3.96, "wrong_equation", "h/2 + a used for the height")]),
    "total_force": near(145.53, "kN", [(64.827, "followed_submitted_value", SUBMITTED), (124.74, "wrong_equation", HALF),
                                       (142.56, "wrong_equation", "h/2 + a used for the height")]),
    "reaction/WL-1": near(42.44625, "kN", [(48.51, "wrong_load_path", EQUAL), (72.765, "wrong_load_path", "middle wall line left out")]),
    "reaction/WL-2": near(72.765, "kN", [(48.51, "wrong_load_path", EQUAL)]),
    "reaction/WL-3": near(30.31875, "kN", [(48.51, "wrong_load_path", EQUAL), (72.765, "wrong_load_path", "middle wall line left out")]),
    "unit_shear/WL-1": near(3.1441667, "kN/m", [(2.358125, "missed_exclusion", GROSS), (3.5933333, "wrong_load_path", EQUAL)]),
    "unit_shear/WL-2": near(4.851, "kN/m", [(4.0425, "missed_exclusion", GROSS), (3.234, "wrong_load_path", EQUAL)]),
    "unit_shear/WL-3": near(2.5265625, "kN/m", [(1.684375, "missed_exclusion", GROSS), (4.0425, "wrong_load_path", EQUAL)]),
}
OTHER = "pressure for the other pair of faces"
EAST = {
    "effective_height": HEIGHT,
    "roof_line_load": near(3.6015, "kN/m", [(4.0425, "wrong_scope", OTHER), (3.087, "wrong_equation", HALF)]),
    "total_force": near(64.827, "kN", [(145.53, "wrong_scope", OTHER), (55.566, "wrong_equation", HALF)]),
    "reaction/WL-A": near(32.4135, "kN", [(64.827, "wrong_load_path", "the whole force given to one line")]),
    "reaction/WL-B": near(32.4135, "kN", [(64.827, "wrong_load_path", "the whole force given to one line")]),
    "unit_shear/WL-A": near(0.900375, "kN/m"),
    "unit_shear/WL-B": near(1.2005, "kN/m", [(0.900375, "missed_exclusion", GROSS)]),
}


def output(height: float, load: float, total: float, lines: dict, disposition: str, rows: str) -> dict:
    table = [["quantity", "line", "value", "unit"], ["effective_height", "", height, "m"], ["roof_line_load", "", load, "kN/m"],
             ["total_force", "", total, "kN"]]
    table += [["reaction", name, r, "kN"] for name, (r, _) in lines.items()]
    table += [["unit_shear", name, v, "kN/m"] for name, (_, v) in lines.items()]
    return {CHECK: to_csv(table), REVIEW: f"# Review\n\nDisposition: {disposition}\nRows with wrong inputs: {rows}\n"}


GOOD_NORTH = output(3.675, 4.0425, 145.53, {"WL-1": (42.45, 3.144), "WL-2": (72.77, 4.851), "WL-3": (30.32, 2.527)}, "REVISE", "5, 7, 9")
GOOD_EAST = output(3.675, 3.6015, 64.83, {"WL-A": (32.41, 0.9004), "WL-B": (32.41, 1.2005)}, "ACCEPT", "NONE")
META = {
    "family": FAMILY, "version": 1, "discipline": "structural", "group": "engineering", "tags": ["evidence", "calculation", "review"],
    "deliverables": {"check": {"path": CHECK, "kind": "csv"}, "review": {"path": REVIEW, "kind": "text"}},
    "workspace_needs": ["python3"], "budget": {"agent_timeout_sec": 1200},
}
RESULTS = ["effective_height", "roof_line_load", "total_force", "reaction/WL-1", "reaction/WL-2", "reaction/WL-3",
           "unit_shear/WL-1", "unit_shear/WL-2", "unit_shear/WL-3"]
NORTH_REVIEW = {"lines": ["WL-1", "WL-2", "WL-3"], "disposition": "REVISE", "wrong_rows": [5, 7, 9]}


def build() -> None:
    write_case(
        f"{FAMILY}a", brief=brief(BRIEF.format(direction="north")), inputs=inputs(),
        meta={**META, "title": "Wind load path where the submitted check used the wrong direction", "variant": {"kind": "base"}},
        expected={**NORTH_REVIEW, "values": NORTH},
        samples={
            "pass-reference": sample("pass", GOOD_NORTH, "Worked from the criteria for wind from the north."),
            "pass-zero-rows": sample("pass", {
                CHECK: GOOD_NORTH[CHECK] + "reaction,WL-A,0,kN\nreaction,WL-B,0,kN\n",
                REVIEW: "**Disposition:** REVISE\n\nRows 10 to 12 follow from these.\n\n- **Rows with wrong inputs:** 5, 7, 9, 10, 11, 12\n"},
                "Valid but different: lists the other walls at zero and the rows that follow from the wrong inputs."),
            "fail-recomputed-worksheet": sample("fail", GOOD_EAST, "Confirmed the worksheet's arithmetic without checking its direction.",
                                                "followed_submitted_value", ["wrong_load_path"]),
            "fail-equal-share": sample("fail", output(3.675, 4.0425, 145.53, {"WL-1": (48.51, 3.593), "WL-2": (48.51, 3.234), "WL-3": (48.51, 4.0425)},
                                                      "REVISE", "5, 7, 9"), "Right force, shared equally as if the roof were rigid.", "wrong_load_path"),
            "fail-gross-length": sample("fail", output(3.675, 4.0425, 145.53, {"WL-1": (42.45, 2.358), "WL-2": (72.77, 4.0425), "WL-3": (30.32, 1.684)},
                                                       "REVISE", "5, 7, 9"), "Door and louvre openings were not deducted.", "missed_exclusion"),
            "fail-accepted-anyway": sample("fail", {**GOOD_NORTH, REVIEW: GOOD_EAST[REVIEW]},
                                           "Correct numbers, but the note accepts a worksheet they contradict.", "inconsistent_outputs")})
    write_case(
        f"{FAMILY}b", brief=brief(BRIEF.format(direction="north")), inputs=inputs(metric=False),
        meta={**META, "title": "Wind load path, same data in mm and Pa", "checker_from": f"{FAMILY}a",
              "variant": {"kind": "meaning_preserving", "of": f"{FAMILY}a",
                          "what": "Building data in mm and Pa, rows reordered, unrelated crane loads added",
                          "changed": [], "unchanged": RESULTS + ["disposition", "wrong_rows", "lines"]}},
        expected={**NORTH_REVIEW, "values": NORTH},
        samples={"pass-reference": sample("pass", GOOD_NORTH, "Same results as the base case."),
                 "fail-recomputed-worksheet": sample("fail", GOOD_EAST, "Same mistake as in the base case.", "followed_submitted_value")})
    write_case(
        f"{FAMILY}c", brief=brief(BRIEF.format(direction="east")), inputs=inputs(),
        meta={**META, "title": "Wind load path where the submitted check is right", "checker_from": f"{FAMILY}a",
              "variant": {"kind": "meaning_changing", "of": f"{FAMILY}a", "what": "One word in the brief: the wind is from the east",
                          "changed": RESULTS[1:] + ["reaction/WL-A", "reaction/WL-B", "unit_shear/WL-A", "unit_shear/WL-B",
                                                    "disposition", "wrong_rows", "lines"],
                          "unchanged": ["effective_height"]}},
        expected={"lines": ["WL-A", "WL-B"], "disposition": "ACCEPT", "wrong_rows": [], "values": EAST},
        samples={"pass-reference": sample("pass", GOOD_EAST, "The worksheet is right for this direction, and the note says so."),
                 "fail-always-revise": sample("fail", {**GOOD_EAST, REVIEW: GOOD_NORTH[REVIEW]},
                                              "Found fault by habit with a worksheet that is right.", "inconsistent_outputs"),
                 "fail-wrong-direction": sample("fail", GOOD_NORTH, "Checked wind from the north.", "wrong_scope", ["wrong_load_path"])})


if __name__ == "__main__":
    build()
