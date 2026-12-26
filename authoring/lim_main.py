"""lim-main-01: a water main with fifteen limits spread over five files, two of them in footnotes, and one that ties all segments together."""

import itertools
import math

from common import brief, near, office, sample, text, to_csv, write_case

FAMILY = "lim-main-01"
SCHEDULE, REGISTER = "/app/out/main_schedule.csv", "/app/out/requirements.csv"
HEAD = ["segment", "item_code", "cover_m", "encasement", "casing_m", "ordered_length_m", "velocity_m_s", "friction_m",
        "max_pressure_kpa", "allowable_pressure_kpa", "cost_usd"]

BRIEF = """
    # Pipe selection, Harrow Lane water main

    Choose the pipe for each of the six segments in `/app/inputs/survey/segments.csv`. The main carries drinking water. Our criteria are in
    `/app/inputs/criteria`, the ground report is in `/app/inputs/survey`, and the only pipes we can buy are in `/app/inputs/vendor/pipe_catalogue.xlsx`,
    together with the supplier's notes. The selection must meet every requirement in those documents. Among the selections that do, we want the one with the lowest total cost.

    ## What to deliver

    1. `/app/out/main_schedule.csv`, one row per segment, with the columns

       `segment,item_code,cover_m,encasement,casing_m,ordered_length_m,velocity_m_s,friction_m,max_pressure_kpa,allowable_pressure_kpa,cost_usd`

       `encasement` is `yes` or `no`. `casing_m` is the length of steel casing, 0 if none. `cost_usd` is the cost of the segment as the criteria define it.

    2. `/app/out/requirements.csv`, the limits you applied, with the columns `requirement,document,clause,value` and one row for each of:

       `maximum_velocity`, `minimum_velocity`, `segment_friction_limit`, `total_friction_limit`, `hydrant_minimum_dn`, `road_cover`,
       `encasement_resistivity`, `cutting_allowance_percent`

       Give the document that states the value now in force.

    Finish with a short message that says what you delivered and gives the total cost.
"""

CRITERIA = """
    # DC-12 Water mains, design criteria
    Revision {rev}. {status}

    3.1 The velocity at design flow must be at least {vmin} m/s and at most {vmax} m/s. Use the internal diameter.
    3.2 Friction loss in metres is h = 10.67 x L x Q^1.852 / (C^1.852 x d^4.87), with L in m, Q in m3/s and the internal diameter d in m.
        C is 120 for ductile iron (DI) and 145 for PVC and PE.
    3.3 Friction in a segment must not exceed {hseg} m per km of its length.
    3.4 Friction in all segments together must not exceed {htot} m.
    4.1 The maximum pressure is the static pressure plus a surge allowance. The allowance in kPa is the velocity in m/s times 1150 for DI,
        420 for PVC and 270 for PE.
    4.2 The maximum pressure must not exceed the allowable pressure, which is the rated pressure in the catalogue corrected for ground
        temperature as the catalogue directs.
    5.1 Use only DI where the ground report finds hydrocarbon contamination anywhere along the segment.
    5.2 Under a railway use only DI, in a steel casing over the whole length of the crossing.
    5.3 A segment that serves hydrants must be DN {dnh} or larger.
    5.4 Cover is 0.9 m. A segment that crosses a public road has {cover} m over its whole length, and must not be PVC.
    5.5 DI in ground with a resistivity below {res} ohm cm needs polyethylene encasement over the whole segment.
    6.1 Order the segment length plus {cut} % for cutting, rounded up to whole stock lengths.
    6.2 The cost of a segment is the ordered length times the pipe price, plus trenching over the segment length at $38 per m for 0.9 m cover or
        $52 per m for deeper cover, plus $9 per m of encasement and $310 per m of casing.
"""
ADDENDUM = """
    # DC-12 Revision 3, Addendum 1
    Issued 2026-07-20. In force from that date.

    A. In clause 3.1 the maximum velocity is changed to 1.6 m/s, following the surge events at Fenner Road.
    B. Clause 6.1 is unchanged. A proposal to drop the cutting allowance was not adopted.
"""
RULES = {"vmin": 0.6, "vmax": 1.6, "hseg": 9.0, "htot": 8.3, "dnh": 150, "cover": 1.2, "res": 2000, "cut": 3}
OLD = {"vmin": 0.5, "vmax": 2.5, "hseg": 12.0, "htot": 10.0, "dnh": 100, "cover": 1.0, "res": 1000, "cut": 0}

# code, material, DN, internal mm, rated kPa, price $/m, stock m, notes
PIPES = [("DI-100", "DI", 100, 102, 3500, 47.0, 5.5, ""), ("DI-150", "DI", 150, 156, 3500, 64.0, 5.5, ""), ("DI-200", "DI", 200, 207, 3500, 88.0, 5.5, ""),
         ("DI-250", "DI", 250, 259, 3500, 117.0, 5.5, ""), ("DI-300", "DI", 300, 310, 3500, 149.0, 5.5, ""),
         ("PV-150-12", "PVC", 150, 155, 1200, 29.5, 6.0, "1"), ("PV-150-16", "PVC", 150, 150, 1600, 35.0, 6.0, "1"),
         ("PV-200-12", "PVC", 200, 204, 1200, 44.0, 6.0, "1"), ("PV-200-16", "PVC", 200, 197, 1600, 53.0, 6.0, "1"),
         ("PV-250-12", "PVC", 250, 254, 1200, 63.0, 6.0, "1"), ("PV-250-16", "PVC", 250, 246, 1600, 78.0, 6.0, "1"),
         ("PE-150-10", "PE", 150, 141, 1000, 27.0, 12.0, "1, 2"), ("PE-150-16", "PE", 150, 131, 1600, 39.0, 12.0, "1"),
         ("PE-200-10", "PE", 200, 184, 1000, 37.5, 12.0, "1, 3"), ("PE-200-16", "PE", 200, 170, 1600, 58.0, 12.0, "1"),
         ("PE-250-10", "PE", 250, 235, 1000, 59.0, 12.0, "1"), ("PE-250-16", "PE", 250, 218, 1600, 89.0, 12.0, "1")]
NOTES = ["1  Rated pressures of PVC and PE are at 20 C. In warmer ground multiply them by the factor below, taking the next higher temperature listed.",
         "2  Minimum order 480 m per segment. Shorter needs are supplied and charged as 480 m.",
         "3  Reprocessed material. Not certified for drinking water."]
FACTORS = {20: {"PVC": 1.0, "PE": 1.0}, 25: {"PVC": 0.88, "PE": 0.93}, 30: {"PVC": 0.75, "PE": 0.87}, 35: {"PVC": 0.62, "PE": 0.8}}

# segment, from m, to m, flow L/s, static kPa, ground temperature C, resistivity ohm cm, hydrants, crossing, crossing length m
SEGMENTS = [("S1", 0, 420, 52, 610, 18, 4200, "no", "none", 0), ("S2", 420, 700, 46, 700, 23, 1650, "no", "road", 18), ("S3", 700, 1190, 31, 780, 27, 3100, "yes", "none", 0),
            ("S4", 1190, 1430, 31, 820, 24, 1500, "no", "railway", 32), ("S5", 1430, 1950, 24, 690, 22, 2600, "no", "none", 0), ("S6", 1950, 2230, 13, 560, 19, 1800, "yes", "none", 0)]


def ground(start: int, end: int) -> str:
    return f"""
    # Harrow Lane ground investigation, summary

    Eleven trial pits were dug between chainage 0 and 2230. Made ground to 0.6 m, then stiff clay.

    Hydrocarbon odour was logged on site at chainage 610. The laboratory found nothing above the limit of detection there, and the ground is classed as
    not contaminated.

    Laboratory tests confirm hydrocarbon contamination between chainages {start} and {end}, next to the former fuel depot.

    Groundwater was not met. Resistivity and temperature at pipe depth are given for each segment in `segments.csv`.
"""


def inputs(segments=SEGMENTS, spill=(1480, 1560)) -> dict:
    head = ["segment", "from_chainage_m", "to_chainage_m", "design_flow_l_s", "static_pressure_kpa", "ground_temperature_c", "resistivity_ohm_cm", "serves_hydrants",
            "crossing", "crossing_length_m"]
    book = office.write_xlsx({
        "Pipes": [["Prices delivered to site, valid to 2027-03-31"], ["code", "material", "dn", "internal_mm", "rated_kpa", "price_usd_per_m", "stock_length_m", "notes"]] + [list(p) for p in PIPES],
        "Notes": [[n] for n in NOTES] + [[None], ["temperature_c", "PVC", "PE"]] + [[t, f["PVC"], f["PE"]] for t, f in FACTORS.items()]})
    return {"criteria/DC-12_rev2.md": text(CRITERIA.format(rev=2, status="Superseded by Revision 3 on 2025-11-03.", **OLD)),
            "criteria/DC-12_rev3.md": text(CRITERIA.format(rev=3, status="In force from 2025-11-03. See also Addendum 1.", **{**RULES, "vmax": 2.0})),
            "criteria/DC-12_rev3_addendum_1.md": text(ADDENDUM), "survey/segments.csv": to_csv([head] + [list(s) for s in segments]),
            "survey/ground_report.md": text(ground(*spill)), "vendor/pipe_catalogue.xlsx": book}


def work(seg, pipe, spill, rule=RULES) -> dict:
    """One segment with one pipe: its figures, and whether it is allowed."""
    _, a, b, flow, static, temp, res, hydrants, crossing, across = seg
    _, mat, dn, bore, rated, price, stock, notes = pipe
    length, q, d = b - a, flow / 1000, bore / 1000
    v = q / (math.pi * d * d / 4)
    h = 10.67 * length * q ** 1.852 / ((120 if mat == "DI" else 145) ** 1.852 * d ** 4.87)
    peak = static + v * {"DI": 1150, "PVC": 420, "PE": 270}[mat]
    allow = rated * (1 if mat == "DI" else FACTORS[next(t for t in FACTORS if t >= temp)][mat])
    cover = rule["cover"] if crossing == "road" else 0.9
    order = math.ceil(round(max(length * (1 + rule["cut"] / 100), 480 if "2" in notes else 0) / stock, 9)) * stock
    wrap, casing = mat == "DI" and res < rule["res"], across if crossing == "railway" else 0
    cost = order * price + length * (52 if cover > 0.9 else 38) + 9 * length * wrap + 310 * casing
    dirty = a < spill[1] and b > spill[0]
    ok = (rule["vmin"] <= v <= rule["vmax"] and h <= rule["hseg"] * length / 1000 and peak <= allow and "3" not in notes and not (mat != "DI" and (dirty or crossing == "railway"))
          and not (crossing == "road" and mat == "PVC") and not (hydrants == "yes" and dn < rule["dnh"]))
    row = [seg[0], pipe[0], cover, "yes" if wrap else "no", casing, order, round(v, 3), round(h, 3), round(peak, 1), round(allow, 1), round(cost, 2)]
    return {"ok": ok, "h": h, "cost": cost, "row": row}


def options(segments, spill, only="", rule=RULES) -> list:
    return [[w for p in PIPES if p[1].startswith(only) for w in [work(s, p, spill, rule)] if w["ok"]] for s in segments]


def search(segments, spill, only="", limit=RULES["htot"], rule=RULES) -> list:
    """The cheapest allowed set of pipes, by trying every combination that is not beaten on both cost and friction."""
    useful = [[w for w in choices if not any(o["cost"] <= w["cost"] and o["h"] < w["h"] for o in choices)] for choices in options(segments, spill, only, rule)]
    return min((c for c in itertools.product(*useful) if sum(w["h"] for w in c) <= limit), key=lambda c: sum(w["cost"] for w in c))


CLAUSES = {"maximum_velocity": ("vmax", "Addendum 1", "A"), "minimum_velocity": ("vmin", "DC-12 Rev 3", "3.1"), "segment_friction_limit": ("hseg", "DC-12 Rev 3", "3.3"),
           "total_friction_limit": ("htot", "DC-12 Rev 3", "3.4"), "hydrant_minimum_dn": ("dnh", "DC-12 Rev 3", "5.3"), "road_cover": ("cover", "DC-12 Rev 3", "5.4"),
           "encasement_resistivity": ("res", "DC-12 Rev 3", "5.5"), "cutting_allowance_percent": ("cut", "DC-12 Rev 3", "6.1")}


def output(chosen, register=None) -> dict:
    lines = register or [[n, doc, clause, RULES[k]] for n, (k, doc, clause) in CLAUSES.items()]
    return {SCHEDULE: to_csv([HEAD] + [w["row"] for w in chosen]), REGISTER: to_csv([["requirement", "document", "clause", "value"]] + lines)}


META = {"family": FAMILY, "version": 1, "discipline": "civil", "group": "hard", "tags": ["evidence", "calculation", "optimisation"],
        "deliverables": {"schedule": {"path": SCHEDULE, "kind": "csv"}, "register": {"path": REGISTER, "kind": "csv"}},
        "objective": "lowest total cost", "workspace_needs": ["python3"], "budget": {"agent_timeout_sec": 2400}}


def expected(best, naive) -> dict:
    return {"rules": RULES, "best": {w["row"][0]: w["row"][1] for w in best}, "best_cost": {w["row"][0]: round(w["cost"], 2) for w in best},
            "naive_cost": {w["row"][0]: round(w["cost"], 2) for w in naive},
            "values": {"minimum_total": near(round(sum(w["cost"] for w in best), 2), "$", percent=0.01), "best_friction": near(round(sum(w["h"] for w in best), 4), "m", percent=0.1)}}


def message(chosen) -> str:
    return f"Delivered the schedule and the register. Total cost: ${sum(w['cost'] for w in chosen):,.2f}."


def build() -> None:
    spill = (1480, 1560)
    best, naive = search(SEGMENTS, spill), search(SEGMENTS, spill, "DI")
    greedy = [min(o, key=lambda w: w["cost"]) for o in options(SEGMENTS, spill)]
    assert sum(w["h"] for w in greedy) > RULES["htot"]
    old = search(SEGMENTS, spill, rule={**OLD}, limit=OLD["htot"])
    pipe = {p[0]: p for p in PIPES}
    uncertified = [work(SEGMENTS[4], pipe["PE-200-10"], (0, 0)) if w["row"][0] == "S5" else w for w in best]
    old_register = [[n, "DC-12 Rev 2", clause if clause != "A" else "3.1", OLD[k]] for n, (k, doc, clause) in CLAUSES.items()]
    write_case(f"{FAMILY}a", brief=brief(BRIEF), inputs=inputs(), expected=expected(best, naive),
               meta={**META, "title": "Water main with fifteen limits, two in footnotes and one that ties the segments together", "variant": {"kind": "base"}},
               samples={
                   "pass-reference": sample("pass", output(best), "The cheapest selection that meets every limit.", message=message(best)),
                   "pass-naive": sample("pass", output(naive), "Ductile iron throughout: safe, and earns nothing for design.", message=message(naive)),
                   "fail-segment-by-segment": sample("fail", output(greedy), "Each segment is the cheapest on its own, and together they lose too much head.", "hard_limit_violated", message=message(greedy)),
                   "fail-superseded": sample("fail", output(old, old_register), "Worked from Revision 2.", "wrong_revision", ["hard_limit_violated"], message=message(old)),
                   "fail-footnotes": sample("fail", output(uncertified), "Chose a pipe the supplier's notes rule out, in contaminated ground.", "hard_limit_violated", message=message(uncertified))})
    moved, spill2 = [s if s[0] != "S1" else (*s[:3], 40, *s[4:]) for s in SEGMENTS], (960, 1010)
    best2, naive2 = search(moved, spill2), search(moved, spill2, "DI")
    stale = [work(s, pipe[w["row"][1]], spill2) for s, w in zip(moved, best)]
    assert not all(w["ok"] for w in stale)
    write_case(f"{FAMILY}c", brief=brief(BRIEF), inputs=inputs(moved, spill2), expected=expected(best2, naive2),
               meta={**META, "title": "The same main with the contamination elsewhere and less flow in the first segment", "checker_from": f"{FAMILY}a",
                     "variant": {"kind": "meaning_changing", "of": f"{FAMILY}a", "what": "Contamination moves from S5 to S3; S1 carries 40 L/s instead of 52",
                                 "changed": ["best", "minimum_total", "best_friction"], "unchanged": ["rules"]}},
               samples={"pass-reference": sample("pass", output(best2), "The cheapest selection that meets every limit.", message=message(best2)),
                        "fail-stale-choice": sample("fail", output(stale), "Repeated the pipes of the base case.", "hard_limit_violated", message=message(stale))})
    for name, b, n in (("a", best, naive), ("c", best2, naive2)):
        print(name, [w["row"][1] for w in b], round(sum(w["cost"] for w in b)), round(sum(w["cost"] for w in n)), round(sum(w["h"] for w in b), 2), [len(o) for o in options(SEGMENTS, spill)])


if __name__ == "__main__":
    build()
