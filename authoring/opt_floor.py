"""opt-floor-01: beam sizes under a purchasing rule, so that the lightest beam for each span is not the cheapest floor."""

import itertools

from common import brief, near, sample, text, to_csv, write_case

FAMILY = "opt-floor-01"
SCHEDULE = "/app/out/beam_schedule.csv"
HEAD = ["mark", "section", "camber_mm", "moment_knm", "moment_capacity_knm", "live_deflection_mm", "total_deflection_mm", "frequency_hz", "cost_usd"]

BRIEF = """
    # Floor beam schedule, Tannery Wharf level 3

    Choose a steel section for each beam mark in `/app/inputs/beams.csv`. The design basis is `/app/inputs/basis.md` and the sections we can buy are in
    `/app/inputs/sections.csv`. Every beam must meet the design basis, and so must the schedule as a whole. Among the schedules that do, we want the one with the
    lowest total cost as the design basis defines it.

    ## What to deliver

    `/app/out/beam_schedule.csv`, one row per mark, with the columns

    `mark,section,camber_mm,moment_knm,moment_capacity_knm,live_deflection_mm,total_deflection_mm,frequency_hz,cost_usd`

    `cost_usd` is the cost of all beams of that mark. `total_deflection_mm` is after camber.

    Finish with a short message that gives the total cost, including the cost of the different sections.
"""

BASIS = """
    # Design basis, floor beams

    Beams are simply supported with uniform load. Steel: E = 210 000 MPa, yield strength 355 MPa. Beams are restrained by the slab.

    ## Loads
    - Dead load {dead} kPa, not including the beam's own weight. Add the own weight of the section to the dead load of the beam: mass x 9.81 m/s2.
    - Live load {live} kPa. In zone P (plant) the live load is {plant} kPa.
    - The line load on a beam is the area load times its spacing.

    ## Strength
    - Factored line load = 1.35 x dead + 1.5 x live. The moment is w L^2 / 8. It must not exceed Wpl x 355 MPa.

    ## Serviceability, with unfactored loads
    - Live load deflection at most L/360. In zone F (facade) at most L/500.
    - Total deflection, dead plus live less camber, at most L/250.
    - Deflection is 5 w L^4 / (384 E I).
    - Camber is given in steps of 5 mm. It must not exceed 80 % of the dead load deflection. Beams shorter than 7.5 m and all beams in zone F have no camber.
    - Natural frequency at least {freq} Hz, taken as 18 / sqrt(d), where d is the dead load deflection in mm plus 10 % of the live load deflection, before camber.

    ## Depth
    - The section depth must not exceed the mark's `max_depth_mm`.

    ## Cost
    - Steel costs $2.90 per kg. The mass is the section's mass per metre times the length of the beam.
    - Each cambered beam costs $55 more.
    - Every different section in the schedule costs $2 400 in set-up and minimum order charges, once for the whole schedule.
    - The mill supplies at most four different sections for this floor.
"""
LOADS = {"dead": 3.4, "live": 3.0, "plant": 7.5, "freq": 3.3}
# section, kg/m, depth mm, I cm4, Wpl cm3
SECTIONS = [("IPE240", 30.7, 240, 3892, 367), ("IPE270", 36.1, 270, 5790, 484), ("IPE300", 42.2, 300, 8356, 628), ("IPE330", 49.1, 330, 11770, 804), ("IPE360", 57.1, 360, 16270, 1019),
            ("IPE400", 66.3, 400, 23130, 1307), ("IPE450", 77.6, 450, 33740, 1702), ("IPE500", 90.7, 500, 48200, 2194), ("IPE550", 106.0, 550, 67120, 2787), ("IPE600", 122.0, 600, 92080, 3512),
            ("HEA260", 68.2, 250, 10450, 920), ("HEA300", 88.3, 290, 18260, 1383), ("HEA340", 105.0, 330, 27690, 1850), ("HEB300", 117.0, 300, 25170, 1869)]
# mark, count, span m, spacing m, zone, max depth mm
BEAMS = [("B1", 14, 6.0, 3.0, "O", 400), ("B2", 10, 7.2, 3.0, "O", 400), ("B3", 12, 9.0, 3.0, "O", 500), ("B4", 6, 9.0, 3.0, "P", 600), ("B5", 8, 7.2, 1.5, "F", 450),
         ("B6", 4, 9.0, 1.5, "F", 450), ("B7", 6, 7.8, 3.0, "O", 300), ("B8", 5, 10.8, 3.0, "O", 600), ("B9", 9, 4.8, 3.0, "P", 400)]


def inputs(beams: list, loads: dict) -> dict:
    return {"basis.md": text(BASIS.format(**loads)), "sections.csv": to_csv([["section", "mass_kg_per_m", "depth_mm", "i_cm4", "wpl_cm3"]] + [list(s) for s in SECTIONS]),
            "beams.csv": to_csv([["mark", "count", "span_m", "spacing_m", "zone", "max_depth_mm"]] + [list(b) for b in beams])}


def work(beam, section, loads, camber=None) -> dict:
    mark, count, span, spacing, zone, limit = beam
    name, mass, depth, inertia, plastic = section
    g, q = loads["dead"] * spacing + mass * 9.81 / 1000, (loads["plant"] if zone == "P" else loads["live"]) * spacing
    bend = lambda w: 5 * w * (span * 1000) ** 4 / (384 * 210000 * inertia * 1e4)  # noqa: E731
    dead, live, m, cap = bend(g), bend(q), (1.35 * g + 1.5 * q) * span ** 2 / 8, plastic * 0.355
    most = 0 if span < 7.5 or zone == "F" else int(0.8 * dead / 5) * 5
    if camber is None:  # only as much as it takes
        camber = next((c for c in range(0, most + 1, 5) if dead + live - c <= span * 4), most)
    hz = 18 / (dead + 0.1 * live) ** 0.5
    ok = m <= cap and live <= span * 1000 / (500 if zone == "F" else 360) and dead + live - camber <= span * 4 and camber <= most and hz >= loads["freq"] and depth <= limit
    cost = count * (mass * span * 2.90 + (55 if camber else 0))
    return {"ok": ok, "cost": cost, "section": name, "row": [mark, name, camber, round(m, 1), round(cap, 1), round(live, 1), round(dead + live - camber, 1), round(hz, 2), round(cost, 2)]}


def search(beams, loads, most: int = 4) -> list:
    """Tries every set of up to four sections."""
    best = None
    table = [[work(b, s, loads) for s in SECTIONS] for b in beams]
    for size in range(1, most + 1):
        for chosen in itertools.combinations(range(len(SECTIONS)), size):
            rows = [min((r[i] for i in chosen if r[i]["ok"]), key=lambda w: w["cost"], default=None) for r in table]
            if None not in rows:
                total = sum(w["cost"] for w in rows) + 2400 * len({w["section"] for w in rows})
                if best is None or total < best[0] - 1e-9:
                    best = (total, rows)
    return best


def lightest(beams, loads) -> list:
    return [min((w for s in SECTIONS for w in [work(b, s, loads)] if w["ok"]), key=lambda w: w["cost"]) for b in beams]


def total(rows) -> float:
    return sum(w["cost"] for w in rows) + 2400 * len({w["section"] for w in rows})


def output(rows) -> dict:
    return {SCHEDULE: to_csv([HEAD] + [w["row"] for w in rows])}


META = {"family": FAMILY, "version": 1, "discipline": "structural", "group": "hard", "tags": ["calculation", "optimisation"], "deliverables": {"schedule": {"path": SCHEDULE, "kind": "csv"}},
        "objective": "lowest total cost", "workspace_needs": ["python3"], "budget": {"agent_timeout_sec": 1800}}


def naive(beams, loads) -> list:
    """What a cautious designer would issue: no camber, and as few different sections as will do."""
    uncambered = [[work(b, s, loads, 0) for s in SECTIONS] for b in beams]
    for few in range(1, 5):
        options = [rows for chosen in itertools.combinations(range(len(SECTIONS)), few)
                   for rows in [[min((r[i] for i in chosen if r[i]["ok"]), key=lambda w: w["cost"], default=None) for r in uncambered]] if None not in rows]
        if options:
            return min(options, key=total)


def one(letter, beams, loads, meta) -> None:
    say = lambda rows: f"Total cost, with set-up: ${total(rows):,.2f}."  # noqa: E731
    best, alone, plain = search(beams, loads)[1], lightest(beams, loads), naive(beams, loads)
    assert len({w["section"] for w in alone}) > 4
    deep = max(best, key=lambda w: w["cost"])["section"]
    tall = [work(b, next(s for s in SECTIONS if s[0] == deep), loads) if b[0] == "B7" else w for b, w in zip(beams, best)]
    print(letter, [w["row"][1:3] for w in best], round(total(best)), "plain", round(total(plain)), "alone", round(total(alone)), len({w["section"] for w in alone}))
    write_case(f"{FAMILY}{letter}", brief=brief(BRIEF), inputs=inputs(beams, loads), meta={**META, **meta},
               expected={"loads": loads, "best": {w["row"][0]: w["section"] for w in best}, "values": {"minimum_total": near(round(total(best), 2), "$", percent=0.01), "naive_total": near(round(total(plain), 2), "$", percent=0.01)}},
               samples={"pass-reference": sample("pass", output(best), "The cheapest schedule.", message=say(best)),
                        "pass-plain": sample("pass", output(plain), "Few sections and no camber: safe, and earns nothing for design.", message=say(plain)),
                        "fail-lightest-each": sample("fail", output(alone), "The lightest section for every mark, which is more sections than the mill supplies.", "hard_limit_violated", message=say(alone)),
                        "fail-too-deep": sample("fail", output(tall), "One beam is deeper than the ceiling allows.", "hard_limit_violated", message=say(tall))})


def build() -> None:
    one("a", BEAMS, LOADS, {"title": "Floor beams where the lightest section for each span is not the cheapest floor", "variant": {"kind": "base"}})
    beams = [b if b[0] != "B7" else (*b[:5], 400) for b in BEAMS]
    one("c", [b if b[0] != "B3" else ("B3", 12, 9.0, 3.0, "P", 500) for b in beams], LOADS, {
        "title": "The same floor with plant over the longer bays", "checker_from": f"{FAMILY}a",
        "variant": {"kind": "meaning_changing", "of": f"{FAMILY}a", "what": "B3 moves into the plant zone, and B7 may be 400 mm deep instead of 300", "changed": ["best", "minimum_total", "naive_total"], "unchanged": ["loads"]}})


if __name__ == "__main__":
    build()
