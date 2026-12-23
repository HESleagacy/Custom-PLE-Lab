"""Small calculation cases: when to round, and which load combination governs."""

from common import brief, sample, text, to_csv, to_json, value, write_case
from small_evidence import case


def rounding() -> None:
    path = "/app/out/conduit_order.json"

    def out(cut, ordered, cost) -> dict:
        return {path: to_json({"sticks_cut": cut, "sticks_ordered": ordered, "cost_usd": cost})}

    # By hand: 3 + 4 + 2 + 6 + 3 + 2 + 5 = 25 sticks; 25 x 1.05 = 26.25, so 27 sticks; 27 x 14.20 = 383.40.
    # Other methods: 68.4 m / 3 = 22.8 -> 23; with 5 %, 23.94 -> 24; 5 % on each run and then rounding, 29.
    late, each = "rounded the total length, so offcuts are reused", "spare added to each run before rounding"
    write_case(
        "cal-rounding-01", brief=brief(f"""
            # Conduit order for panel LP-3

            Work out how much conduit to order for the runs in `/app/inputs/conduit_runs.csv`, following `/app/inputs/ordering_rules.md`.

            ## What to deliver

            `{path}` with these fields: `sticks_cut` (whole sticks needed for the runs, without spare), `sticks_ordered` (with spare) and
            `cost_usd`.

            Finish with a short message saying what you delivered.
        """),
        meta=case("cal-rounding-01", "Conduit order that is rounded run by run", "electrical", ["calculation", "rounding"], {"answer": {"path": path, "kind": "json"}}),
        inputs={
            "conduit_runs.csv": to_csv([["run", "length", "unit"], ["R1", 7.4, "m"], ["R2", 11.9, "m"], ["R3", 3.1, "m"], ["R4", 17.6, "m"], ["R5", 8900, "mm"],
                                        ["R6", 5.2, "m"], ["R7", 14.3, "m"]]),
            "ordering_rules.md": text("""
                # Conduit ordering rules

                1. Conduit comes in 3.0 m sticks.
                2. An offcut from one run may not be used in another, so round each run up to whole sticks.
                3. Add 5 % spare to the total number of sticks, then round up to whole sticks.
                4. Conduit costs $14.20 per stick ordered.
            """)},
        expected={"values": {
            "sticks_cut": value(25, 0.01, "sticks", [(23, "wrong_rounding", late), (22.8, "wrong_rounding", "not rounded")]),
            "sticks_ordered": value(27, 0.01, "sticks", [(24, "wrong_rounding", late), (29, "wrong_rounding", each), (25, "missed_allowance", "spare left out"),
                                                        (26, "wrong_rounding", "rounded to the nearest stick, not up"), (26.25, "wrong_rounding", "not rounded")]),
            "cost_usd": value(383.40, 0.01, "$", [(340.80, "wrong_rounding", late), (411.80, "wrong_rounding", each), (355.00, "missed_allowance", "spare left out"),
                                                  (369.20, "wrong_rounding", "rounded to the nearest stick, not up"), (372.75, "wrong_rounding", "not rounded")])}},
        samples={"pass-reference": sample("pass", out(25, 27, 383.40), "Rounded each run, then the spare."),
                 "fail-rounded-once": sample("fail", out(23, 24, 340.80), "Divided the total length by the stick length.", "wrong_rounding"),
                 "fail-no-spare": sample("fail", out(25, 25, 355.00), "Left out the 5 % spare.", "missed_allowance"),
                 "fail-spare-first": sample("fail", out(25, 29, 411.80), "Added spare to every run.", "wrong_rounding")})


def envelope() -> None:
    path = "/app/out/anchor.json"

    def out(uplift, up, compression, down, anchors) -> dict:
        return {path: to_json({"net_uplift_kn": uplift, "uplift_combination": up, "compression_kn": compression, "compression_combination": down, "anchors": anchors})}

    # By hand. Uplift: 0.9 x 18 - 31 = -14.8 kN; 1.2 x 18 - 31 + 0.5 x 12 = -3.4 kN. So 14.8 kN, and 14.8 / 12 rounds up to 2 anchors.
    # Compression: 1.4 x 18 = 25.2; 1.2 x 18 + 1.6 x 12 = 40.8; 1.2 x 18 + 9 + 0.5 x 12 = 36.6. So 40.8 kN.
    write_case(
        "cal-envelope-01", brief=brief(f"""
            # Base plate anchors for canopy post CP-2

            Find the governing uplift and the governing compression at the base of the post, and the number of anchors. The loads are in
            `/app/inputs/post_loads.csv` and the rules in `/app/inputs/combinations.md`.

            ## What to deliver

            `{path}` with these fields: `net_uplift_kn` (a positive number), `uplift_combination`, `compression_kn`, `compression_combination` and
            `anchors`. Write each combination as it appears in the rules, for example `1.4D`.

            Finish with a short message saying what you delivered.
        """),
        meta=case("cal-envelope-01", "Anchor design where dead load helps", "structural", ["calculation"], {"answer": {"path": path, "kind": "json"}}),
        inputs={
            "post_loads.csv": to_csv([["load", "symbol", "axial_kn", "note"], ["Dead", "D", 18, "Positive is compression"], ["Roof live", "L", 12, ""],
                                      ["Wind, downward case", "W", 9, "Check both wind cases"], ["Wind, upward case", "W", -31, "Check both wind cases"]]),
            "combinations.md": text("""
                # Load combinations and anchors

                1. 1.4D
                2. 1.2D + 1.6L
                3. 1.2D + 1.0W + 0.5L
                4. 0.9D + 1.0W

                Check every combination with each wind case. Each anchor resists 12 kN of factored uplift. Use the smallest whole number that
                is enough.
            """)},
        expected={"combinations": {"uplift": "0.9D + 1.0W", "compression": "1.2D + 1.6L"}, "values": {
            "net_uplift_kn": value(14.8, 0.05, "kN", [(3.4, "wrong_combination", "combination 3, where more dead load resists"), (9.4, "wrong_combination", "1.2D used with uplift"),
                                                      (13.0, "wrong_combination", "loads not factored"), (31.0, "wrong_combination", "dead load ignored")]),
            "compression_kn": value(40.8, 0.05, "kN", [(36.6, "wrong_combination", "combination 3"), (25.2, "wrong_combination", "combination 1"),
                                                       (30.0, "wrong_combination", "loads not factored")]),
            "anchors": value(2, 0.01, "", [(1, "wrong_combination", "enough only for the smaller uplift"), (3, "wrong_combination", "sized without the dead load")])}},
        samples={"pass-reference": sample("pass", out(14.8, "0.9D + 1.0W", 40.8, "1.2D + 1.6L", 2), "Checked every combination in both directions."),
                 "fail-gravity-factor": sample("fail", out(3.4, "1.2D + 1.0W + 0.5L", 40.8, "1.2D + 1.6L", 1),
                                               "Used the combination with the larger factors, where the dead load hides the uplift.", "wrong_combination"),
                 "fail-unfactored": sample("fail", out(13.0, "D + W", 30.0, "D + L", 2), "Did not factor the loads.", "wrong_combination")})


if __name__ == "__main__":
    rounding()
    envelope()
