"""ele-feeder-01: feeder sizing where the obvious size passes ampacity and fails voltage drop."""

from common import brief, sample, text, to_csv, value, write_case

FAMILY = "ele-feeder-01"
SCHEDULE, REGISTER = "/app/out/feeder_schedule.csv", "/app/out/requirements.csv"

BRIEF = """
    # Feeder cable selection, Marlow Street Pumping Station

    Select the cable for each feeder in `/app/inputs/load_list.csv`. The supply is 400 V, three-phase. Our cable standard is
    in `/app/inputs/standards` and the only cables we can buy are in `/app/inputs/cable_data.csv`. Every selection must
    meet the standard. Among the selections that do, choose the one with the lowest installed cost.

    ## What to deliver

    1. `/app/out/feeder_schedule.csv`, one row per feeder, with the columns

       `feeder,conductor_mm2,sets,design_length_m,derated_ampacity_a,voltage_drop_pct,cost_usd,governing_limit`

       `derated_ampacity_a` is for all sets together. `governing_limit` is what rules out the next smaller conductor in
       the table with the same number of sets: `ampacity`, `voltage_drop` or `minimum_size`. Write `none` if nothing does. If more
       than one does, naming one of them is enough.

    2. `/app/out/requirements.csv`, the limits you applied, with the columns `requirement,document,revision,clause,value,unit`
       and one row for each of:

       `running_current_factor`, `voltage_drop_limit`, `length_allowance_per_end`, `parallel_minimum_size`,
       `parallel_maximum_sets`, `life_safety_minimum_size`

    Finish with a short message saying what you delivered.
"""

REV_B = """
    # ES-210 Low-voltage feeder cables
    Revision B, 2026-03-02. In force. Replaces Revision A.

    4.1 Size each feeder for a design current of 1.25 times its running current.
    4.2 The derated ampacity is the table ampacity times the ambient factor, the grouping factor and the number of sets.
        It must not be less than the design current.
    4.3 Voltage drop must not exceed 3.0 % of the supply voltage at the running current. With the current per set I, the design
        length L in km, and R and X per km:  drop = sqrt(3) x I x L x (R cos(phi) + X sin(phi)).
    4.4 The design length is the route length plus 5 m at each end for terminations.
    4.5 Conductors may be run in parallel in sets of one three-phase circuit each. Use no more than 3 sets, and no conductor smaller
        than 70 mm2 when there is more than one set.
    4.6 Feeders serving life-safety loads must not be smaller than 50 mm2, whatever the load.
    4.7 Installed cost is, for each set, the cable price times the design length plus $360 for terminations.
"""

REV_A = """
    # ES-210 Low-voltage feeder cables
    Revision A, 2021-06-14.

    4.1 Size each feeder for a design current of 1.25 times its running current.
    4.2 The derated ampacity is the table ampacity times the ambient factor, the grouping factor and the number of sets.
        It must not be less than the design current.
    4.3 Voltage drop must not exceed 5.0 % of the supply voltage at the running current. With the current per set I, the design
        length L in km, and R and X per km:  drop = sqrt(3) x I x L x (R cos(phi) + X sin(phi)).
    4.4 The design length is the route length.
    4.5 Conductors may be run in parallel in sets of one three-phase circuit each. Use no more than 4 sets, and no conductor smaller
        than 35 mm2 when there is more than one set.
    4.6 Feeders serving life-safety loads must not be smaller than 35 mm2, whatever the load.
    4.7 Installed cost is, for each set, the cable price times the design length plus $360 for terminations.
"""

# size mm2, ampacity A, R and X ohm/km, price $/m
CABLES = [(25, 112, 0.870, 0.084, 15.40), (35, 139, 0.627, 0.083, 18.10), (50, 168, 0.463, 0.083, 23.40), (70, 213, 0.321, 0.082, 36.90),
          (95, 258, 0.232, 0.082, 49.80), (120, 299, 0.184, 0.080, 61.50), (150, 344, 0.150, 0.080, 76.00), (185, 392, 0.121, 0.080, 93.50)]
# feeder, service, running A, power factor, route m, ambient factor, grouping factor, life safety
LOADS = [("F1", "Remote intake pump", 120, 0.85, 200, 0.91, 0.88, "no"), ("F2", "Main pump switchboard", 190, 0.90, 35, 0.87, 0.79, "no"),
         ("F3", "Smoke exhaust fan", 42, 0.88, 48, 0.91, 1.00, "yes")]


def inputs(route_f1: int = 200, other_units: bool = False) -> dict:
    loads = [(LOADS[0][:4] + (route_f1,) + LOADS[0][5:])] + LOADS[1:]
    cables, extra = CABLES, {}
    names = ["conductor_mm2", "ampacity_a", "r_ohm_per_km", "x_ohm_per_km", "price_usd_per_m"]
    route = "route_length_m"
    if other_units:
        loads = [x[:4] + (x[4] / 1000,) + x[5:] for x in (loads[2], loads[0], loads[1])]
        cables, route = CABLES[::-1], "route_length_km"
        names[2:4] = ["r_mohm_per_m", "x_mohm_per_m"]
        extra = {"lighting_circuits.csv": to_csv([["circuit", "area", "load_w", "note"], ["L1", "Pump hall", 1840, "Not part of this selection"],
                                                  ["L2", "Control room", 620, "Not part of this selection"]])}
    header = ["feeder", "service", "running_current_a", "power_factor", route, "ambient_factor", "grouping_factor", "life_safety"]
    return {"standards/ES-210_rev_A.md": text(REV_A), "standards/ES-210_rev_B.md": text(REV_B),
            "cable_data.csv": to_csv([names] + [list(c) for c in cables]), "load_list.csv": to_csv([header] + [list(x) for x in loads]), **extra}


# Worked by hand for the best selection of each feeder (sin(phi) = 0.526783 and 0.435890 for F1 and F2, 0.474974 for F3).
#   F1, 210 m: 1x70 has ampacity 213 x 0.8008 = 170.6 >= 150 A but drops 3.449 %. 1x95 drops 2.623 % and costs 49.80 x 210 + 360 = 10818.
#       2x50 would cost 10548, but clause 4.5 does not allow it.
#   F2, 45 m: 1x150 carries 344 x 0.6873 = 236.4 A, just under 237.5 A. 2x70 carries 292.8 A and costs 2 x (36.90 x 45 + 360) = 4041;
#       1x185 costs 4567.50, and 2x50 at 2826 is not allowed.
#   F3, 58 m: 25 mm2 would do electrically, but clause 4.6 sets 50 mm2: 23.40 x 58 + 360 = 1717.20.
#   F1 with a 150 m route, 160 m: 1x70 drops 2.628 % and costs 36.90 x 160 + 360 = 6264.
REQUIREMENTS = {
    name: dict(zip(("value", "clause", "unit", "old"), row)) for name, row in {
        "running_current_factor": (1.25, "4.1", "", 1.25), "voltage_drop_limit": (3.0, "4.3", "%", 5.0), "length_allowance_per_end": (5, "4.4", "m", 0),
        "parallel_minimum_size": (70, "4.5", "mm2", 35), "parallel_maximum_sets": (3, "4.5", "", 4), "life_safety_minimum_size": (50, "4.6", "mm2", 35)}.items()
}


def expected(best: dict, drop_f1: float, cost_f1: float) -> dict:
    return {"revision": "B", "requirements": REQUIREMENTS, "best": best, "values": {
        "F1/voltage_drop_pct": value(drop_f1, 0.02, "%"), "F1/cost_usd": value(cost_f1, 1, "$"),
        "F2/voltage_drop_pct": value(0.6010, 0.02, "%"), "F2/cost_usd": value(4041.0, 1, "$"),
        "F3/voltage_drop_pct": value(0.4714, 0.02, "%"), "F3/cost_usd": value(1717.2, 1, "$"),
        "minimum_cost": value(round(cost_f1 + 4041.0 + 1717.2, 2), 1, "$")}}


def output(rows: list, revision: str = "B", values=(1.25, 3.0, 5, 70, 3, 50), clauses=("4.1", "4.3", "4.4", "4.5", "4.5", "4.6")) -> dict:
    head = ["feeder", "conductor_mm2", "sets", "design_length_m", "derated_ampacity_a", "voltage_drop_pct", "cost_usd", "governing_limit"]
    units = ["", "%", "m", "mm2", "sets", "mm2"]
    register = [[name, "ES-210", revision, clause, v, unit] for name, clause, v, unit in zip(REQUIREMENTS, clauses, values, units)]
    return {SCHEDULE: to_csv([head] + rows), REGISTER: to_csv([["requirement", "document", "revision", "clause", "value", "unit"]] + register)}


F1 = ["F1", 95, 1, 210, 206.6, 2.62, 10818.00, "voltage_drop"]
F2 = ["F2", 70, 2, 45, 292.8, 0.60, 4041.00, "minimum_size"]
F3 = ["F3", 50, 1, 58, 152.9, 0.47, 1717.20, "minimum_size"]
SHORT_F1 = ["F1", 70, 1, 160, 170.6, 2.63, 6264.00, "ampacity"]
META = {
    "family": FAMILY, "version": 2, "discipline": "electrical", "group": "engineering", "tags": ["evidence", "calculation", "optimisation"],
    "deliverables": {"schedule": {"path": SCHEDULE, "kind": "csv"}, "register": {"path": REGISTER, "kind": "csv"}},
    "objective": "lowest installed cost", "workspace_needs": ["python3"], "budget": {"agent_timeout_sec": 1200},
}
SAME = ["F2/voltage_drop_pct", "F2/cost_usd", "F3/voltage_drop_pct", "F3/cost_usd", "requirements", "revision"]
MOVED = ["F1/voltage_drop_pct", "F1/cost_usd", "minimum_cost", "best"]


def build() -> None:
    base = expected({"F1": [95, 1], "F2": [70, 2], "F3": [50, 1]}, 2.6232, 10818.0)
    write_case(
        f"{FAMILY}a", brief=brief(BRIEF), inputs=inputs(),
        meta={**META, "title": "Feeder sizing where ampacity alone picks too small a cable", "variant": {"kind": "base"}},
        expected=base,
        samples={
            "pass-reference": sample("pass", output([F1, F2, F3]), "The cheapest selection that meets every clause."),
            "pass-costlier": sample("pass", output([["F1", 120, 1, "210 m", 239.4, 2.17, "$13,275.00", "none"], ["F2", 185, 1, 45, 269.42, 0.532, 4567.5, "ampacity"], F3]),
                                    "Valid but not cheapest: every limit is met, so it passes with a lower score."),
            "fail-ampacity-only": sample("fail", output([["F1", 70, 1, 210, 170.6, 3.45, 8109.00, "ampacity"], F2, F3]),
                                         "Sized for current alone; its own voltage drop is over the limit.", "hard_limit_violated"),
            "fail-says-it-passes": sample("fail", output([["F1", 70, 1, 210, 170.6, 2.95, 8109.00, "ampacity"], F2, F3]),
                                          "Same cable, with a voltage drop reported as within the limit.", "hard_limit_violated", ["false_verification"]),
            "fail-small-parallel": sample("fail", output([["F1", 50, 2, 210, 269.1, 2.39, 10548.00, "voltage_drop"], F2, F3]),
                                          "Cheaper, but the standard does not allow 50 mm2 in parallel.", "hard_limit_violated"),
            "fail-old-standard": sample("fail", output([["F1", 70, 1, 200, 170.6, 3.28, 7740.00, "ampacity"], ["F2", 50, 2, 35, 230.9, 0.65, 2358.00, "ampacity"],
                                                        ["F3", 35, 1, 48, 126.5, 0.51, 1228.80, "minimum_size"]], "A", (1.25, 5.0, 0, 35, 4, 35)),
                                        "Worked from Revision A, which has been replaced.", "wrong_revision", ["hard_limit_violated"]),
            "fail-no-allowance": sample("fail", output([["F1", 95, 1, 200, 206.6, 2.50, 10320.00, "voltage_drop"], ["F2", 70, 2, 35, 292.8, 0.47, 3303.00, "minimum_size"],
                                                        ["F3", 50, 1, 48, 152.9, 0.39, 1483.20, "minimum_size"]]),
                                        "Listed the termination allowance but did not apply it.", "missed_allowance"),
            "fail-feeder-missing": sample("fail", output([F1, F2]), "The smallest feeder was left out.", "missing_item")})
    write_case(
        f"{FAMILY}b", brief=brief(BRIEF), inputs=inputs(other_units=True),
        meta={**META, "title": "Feeder sizing, same data in other units and order", "checker_from": f"{FAMILY}a",
              "variant": {"kind": "meaning_preserving", "of": f"{FAMILY}a",
                          "what": "Route lengths in km, impedances in milliohm per metre, tables reordered, unrelated circuits added",
                          "changed": [], "unchanged": MOVED + SAME}},
        expected=base,
        samples={"pass-reference": sample("pass", output([F1, F2, F3]), "Same selection as the base case."),
                 "fail-ampacity-only": sample("fail", output([["F1", 70, 1, 210, 170.6, 3.45, 8109.00, "ampacity"], F2, F3]),
                                              "Same mistake as in the base case.", "hard_limit_violated")})
    write_case(
        f"{FAMILY}c", brief=brief(BRIEF), inputs=inputs(150),
        meta={**META, "title": "Feeder sizing with a shorter route", "checker_from": f"{FAMILY}a",
              "variant": {"kind": "meaning_changing", "of": f"{FAMILY}a", "what": "F1 route length is 150 m instead of 200 m",
                          "changed": MOVED, "unchanged": SAME}},
        expected=expected({"F1": [70, 1], "F2": [70, 2], "F3": [50, 1]}, 2.6276, 6264.0),
        samples={"pass-reference": sample("pass", output([SHORT_F1, F2, F3]), "The shorter route lets F1 drop a size."),
                 "pass-kept-larger": sample("pass", output([["F1", 95, 1, 160, 206.6, 2.00, 8328.00, "none"], F2, F3]),
                                            "Kept the base case's size: safe, but costs more than it needs to."),
                 "fail-stale-length": sample("fail", output([F1, F2, F3]), "Repeated the base case's F1 row for a route that is now shorter.", "wrong_value")})


if __name__ == "__main__":
    build()
