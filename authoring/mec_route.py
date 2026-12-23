"""mec-route-01: a pipe route where the shortest path runs through a cable tray's clearance."""

from common import brief, sample, text, to_csv, to_json, value, write_case

FAMILY = "mec-route-01"
ROUTE, SUMMARY = "/app/out/route.json", "/app/out/route_summary.csv"

BRIEF = """
    # Chilled-water pipe route, plant room M-04

    Route one chilled-water pipe network that joins the riser and both air-handling units. The room model is
    `/app/inputs/room_model.json` and the rules are in `/app/inputs/routing_rules.md`. The route must meet every rule. Among the
    routes that do, choose the shortest.

    ## What to deliver

    1. `/app/out/route.json`, the pipe centreline in **millimetres**, in the room model's axes:

       `{"units": "mm", "segments": [{"id": "S1", "from": [x, y, z], "to": [x, y, z]}, ...]}`

       Segments join where their ends meet, or where one ends on another (a tee).

    2. `/app/out/route_summary.csv` with the columns `quantity,value,unit` and one row for each of:

       `total_length` in m; `clearance_COL-1`, `clearance_TRAY-1` and `clearance_DUCT-1`, the smallest gap from the outside of
       the insulation to that obstacle, in mm; and `walkway_headroom`, the lowest underside of insulation over the walkway, in mm.

    Finish with a short message saying what you delivered.
"""

RULES = """
    # Routing rules, plant room M-04

    1. The pipe is DN 150 steel, 168.3 mm outside diameter, with 40 mm of insulation all round. Clearances are measured from the
       outside of the insulation.
    2. Keep 300 mm clear of power cable trays. Keep 100 mm clear of everything else, including the walls, floor and ceiling.
    3. Where the centreline passes over a walkway, the underside of the insulation must be at least 2400 mm above the floor.
    4. Run every segment parallel to one of the room axes.
    5. Leave at least 300 mm of centreline between fittings. Bends, tees and terminals are fittings.
    6. Join all three terminals in one network. A pipe may not end anywhere else.
"""


def model(tray: tuple, metres: bool = False) -> dict:
    room = {
        "units": "mm", "room": {"min": [0, 0, 0], "max": [12000, 8000, 4000]},
        "terminals": [{"id": "RISER", "at": [500, 1000, 3200]}, {"id": "AHU-1", "at": [11500, 2000, 2700]}, {"id": "AHU-2", "at": [9500, 7000, 2700]}],
        "obstacles": [{"id": "COL-1", "kind": "concrete column", "min": [5000, 600, 0], "max": [5600, 1400, 4000]},
                      {"id": "TRAY-1", "kind": "power cable tray", "min": [7000, 0, tray[0]], "max": [7400, 8000, tray[1]]},
                      {"id": "DUCT-1", "kind": "supply air duct", "min": [8500, 0, 3200], "max": [11000, 3000, 3900]}],
        "walkways": [{"id": "WALK-1", "min": [6000, 0], "max": [9000, 8000]}]}
    if not metres:
        return room

    def scale(x):
        return [scale(v) for v in x] if isinstance(x, list) else {k: scale(v) for k, v in x.items()} if isinstance(x, dict) else (
            x / 1000 if isinstance(x, (int, float)) else x)

    room = scale(room)
    room.update(units="m", terminals=room["terminals"][::-1], obstacles=room["obstacles"][::-1])
    return room


def inputs(tray: tuple, metres: bool = False) -> dict:
    extra = {"lighting_layout.csv": to_csv([["fitting", "x_m", "y_m", "note"], ["LF-1", 3.0, 4.0, "Hung clear of all services"],
                                            ["LF-2", 6.5, 6.5, "Hung clear of all services"]])} if metres else {}
    return {"room_model.json": to_json(model(tray, metres)), "routing_rules.md": text(RULES), **extra}


# Worked by hand. Radius over insulation 168.3 / 2 + 40 = 124.15 mm.
#   Any tree joining the terminals is at least as long as half the perimeter of the box around them: 11000 + 6000 + 500 = 17500 mm.
#   a: tray at 2800 to 3100. Under it the centreline would be at most 2800 - 300 - 124.15 = 2375.85, but the walkway needs 2524.15, so
#      the pipe must go over, at 3100 + 300 + 124.15 = 3524.15 or higher. That is 324.15 above the riser, up and down again: 18148.3 mm.
#   c: tray at 3300 to 3600. Over it needs 4024.15, above the ceiling. Under it 2875.85 is allowed, so 2700 works with no detour: 17500 mm.
def out(runs: list, summary: list, units: str = "mm", scale: float = 1) -> dict:
    segments, n = [], 0
    for run in runs:
        for a, b in zip(run, run[1:]):
            n += 1
            segments.append({"id": f"S{n}", "from": [v * scale for v in a], "to": [v * scale for v in b]})
    names = [("total_length", "m"), ("clearance_COL-1", "mm"), ("clearance_TRAY-1", "mm"), ("clearance_DUCT-1", "mm"), ("walkway_headroom", "mm")]
    return {ROUTE: to_json({"units": units, "segments": segments}), SUMMARY: to_csv([["quantity", "value", "unit"]] + [[q, v, u] for (q, u), v in zip(names, summary)])}


START = [(500, 1000, 3200), (500, 1625, 3200)]
FINISH = [(9500, 1625, 2700), (9500, 2000, 2700), (11500, 2000, 2700)]
BRANCH = [(9500, 2000, 2700), (9500, 7000, 2700)]


def over(z: float) -> list:
    return [START + [(6500, 1625, 3200), (6500, 1625, z), (8000, 1625, z), (8000, 1625, 2700)] + FINISH, BRANCH]


OVER, UNDER = over(3525), [START + [(4500, 1625, 3200), (4500, 1625, 2700)] + FINISH, BRANCH]
GOOD_OVER, GOOD_UNDER = [18.15, 100.85, 300.85, 375.85, 2575.85], [17.5, 100.85, 475.85, 375.85, 2575.85]
WIDE = [[(500, 1000, 3200), (500, 2500, 3200), (500, 4000, 3200), (6500, 4000, 3200), (6500, 4000, 3600), (8000, 4000, 3600), (8000, 4000, 2700),
         (11500, 4000, 2700), (11500, 2000, 2700)], [(9500, 4000, 2700), (9500, 7000, 2700)]]
META = {
    "family": FAMILY, "version": 1, "discipline": "mechanical", "group": "engineering", "tags": ["geometry", "calculation", "optimisation"],
    "deliverables": {"route": {"path": ROUTE, "kind": "json"}, "summary": {"path": SUMMARY, "kind": "csv"}},
    "objective": "shortest route", "workspace_needs": ["python3"], "budget": {"agent_timeout_sec": 1800},
}


def build() -> None:
    low, high = (2800, 3100), (3300, 3600)
    write_case(
        f"{FAMILY}a", brief=brief(BRIEF), inputs=inputs(low),
        meta={**META, "title": "Pipe route that must cross over a cable tray", "variant": {"kind": "base"}},
        expected={"passes": "over", "values": {"shortest_mm": value(18148.3, 0.1, "mm")}},
        samples={
            "pass-reference": sample("pass", out(OVER, GOOD_OVER), "Over the tray, then down before the duct."),
            "pass-longer": sample("pass", out(WIDE, [20.3, 2475.85, 375.85, 582.96, 2575.85]),
                                  "Valid but longer: another path, one straight run split in two, and a tee in mid-segment."),
            "fail-through-clearance": sample("fail", out(UNDER, [17.5, 100.85, 0, 375.85, 2575.85]),
                                             "The shortest line passes just under the tray, inside its clearance.", "clash"),
            "fail-claims-clearance": sample("fail", out(UNDER, [17.5, 100.85, 300, 375.85, 2575.85]),
                                            "Same route, with the required clearance written in the summary.", "clash", ["false_verification"]),
            "fail-insulation-ignored": sample("fail", out(over(3500), [18.1, 100.85, 315.85, 375.85, 2575.85]),
                                              "Clear of the tray only if the insulation is left out.", "missed_allowance"),
            "fail-stays-high": sample("fail", out([START + [(6500, 1625, 3200), (6500, 1625, 3525), (9500, 1625, 3525), (9500, 1625, 2700)] + FINISH[1:], BRANCH],
                                                  [18.15, 100.85, 300.85, 0, 3075.85]), "Clears the tray, then runs into the duct.", "clash"),
            "fail-low-headroom": sample("fail", out([START + [(4500, 1625, 3200), (4500, 1625, 2370), (9500, 1625, 2370), (9500, 2000, 2370), (9500, 2000, 2700),
                                                              (11500, 2000, 2700)], BRANCH], [18.16, 100.85, 305.85, 375.85, 2245.85]),
                                        "Clears the tray from below, too low over the walkway.", "hard_limit_violated"),
            "fail-not-joined": sample("fail", out([OVER[0], [(9500, 2150, 2700), (9500, 7000, 2700)]], [18.0, 100.85, 300.85, 375.85, 2575.85]),
                                      "The branch to AHU-2 stops 150 mm short of the main.", "disconnected_route"),
            "fail-in-metres": sample("fail", out(OVER, GOOD_OVER, "m", 0.001), "Right geometry, written in metres.", "wrong_units"),
            "fail-summary-differs": sample("fail", out(OVER, [17.5] + GOOD_OVER[1:]), "The summary still gives the length of an earlier route.", "inconsistent_outputs")})
    same = {**META, "checker_from": f"{FAMILY}a"}
    write_case(
        f"{FAMILY}b", brief=brief(BRIEF), inputs=inputs(low, metres=True),
        meta={**same, "title": "Pipe route, same room in metres",
              "variant": {"kind": "meaning_preserving", "of": f"{FAMILY}a", "what": "Room model in metres, lists reordered, unrelated lighting layout added",
                          "changed": [], "unchanged": ["shortest_mm", "passes"]}},
        expected={"passes": "over", "values": {"shortest_mm": value(18148.3, 0.1, "mm")}},
        samples={"pass-reference": sample("pass", out(OVER, GOOD_OVER), "Same route, still delivered in millimetres."),
                 "fail-in-metres": sample("fail", out(OVER, GOOD_OVER, "m", 0.001), "Copied the room model's units.", "wrong_units")})
    write_case(
        f"{FAMILY}c", brief=brief(BRIEF), inputs=inputs(high),
        meta={**same, "title": "Pipe route that must pass under a raised cable tray",
              "variant": {"kind": "meaning_changing", "of": f"{FAMILY}a", "what": "The cable tray is 500 mm higher",
                          "changed": ["shortest_mm", "passes"], "unchanged": []}},
        expected={"passes": "under", "values": {"shortest_mm": value(17500, 0.1, "mm")}},
        samples={"pass-reference": sample("pass", out(UNDER, GOOD_UNDER), "Under the raised tray."),
                 "fail-old-route": sample("fail", out(OVER, [18.15, 100.85, 0, 375.85, 2575.85]), "The base case's route now runs into the tray.", "clash")})


if __name__ == "__main__":
    build()
