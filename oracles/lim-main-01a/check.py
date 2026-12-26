"""Grades the lim-main-01 family. See NOTES.md for what each check is for."""

import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "labkit").is_dir())))

from labkit import BLOCKED, main, office, said, to_number  # noqa: E402
from labkit.shared import register, rows, share_quality  # noqa: E402

HEAD = ["segment", "item_code", "cover_m", "encasement", "casing_m", "ordered_length_m", "velocity_m_s", "friction_m", "max_pressure_kpa",
        "allowable_pressure_kpa", "cost_usd"]
# DC-12, naming Revision 3 or none; the addendum only beside it, as in "DC-12 Rev 3 incl. Addendum 1"
REV3 = r"^(?=.*12)(?:(?=.*rev[a-z]*[ ._-]*3)|(?!.*rev[a-z]*[ ._-]*\d))(?:(?!add).|(?:\bincl\w*\.?|\bwith|\bplus|\band|\bby|[+&(;])\s*[\w./-]*add)*$"
REV2 = {"vmax": (2.0, 2.5), "vmin": 0.5, "hseg": 12, "htot": 10, "dnh": 100, "cover": 1.0, "res": 1000, "cut": 0}
CITED = {"maximum_velocity": ("vmax", "a"), "minimum_velocity": ("vmin", "3.1"), "segment_friction_limit": ("hseg", "3.3"), "total_friction_limit": ("htot", "3.4"),
         "hydrant_minimum_dn": ("dnh", "5.3"), "road_cover": ("cover", "5.4"), "encasement_resistivity": ("res", "5.5"), "cutting_allowance_percent": ("cut", "6.1")}
SURGE, ROUGH = {"DI": 1150, "PVC": 420, "PE": 270}, {"DI": 120, "PVC": 145, "PE": 145}


def _load(inputs: Path) -> tuple:
    book = office.read_xlsx((inputs / "vendor/pipe_catalogue.xlsx").read_bytes())
    table = [[c.value for c in row] for row in book["Pipes"][1:]]
    pipes = {r[0]: dict(zip(table[0], r)) for r in table[1:]}
    factors = {int(r[0].value): {"PVC": r[1].value, "PE": r[2].value, "DI": 1} for r in book["Notes"] if len(r) == 3 and isinstance(r[0].value, (int, float))}
    report = " ".join((inputs / "survey/ground_report.md").read_text(encoding="utf-8").split())
    spill = [float(v) for v in re.search(r"contamination between chainages (\d+) and (\d+)", report).groups()]
    segments = {}
    for r in rows(inputs / "survey/segments.csv"):
        start, end = float(r["from_chainage_m"]), float(r["to_chainage_m"])
        segments[r["segment"]] = {"length": end - start, "flow": float(r["design_flow_l_s"]) / 1000, "static": float(r["static_pressure_kpa"]), "temp": float(r["ground_temperature_c"]),
                                  "res": float(r["resistivity_ohm_cm"]), "hydrants": r["serves_hydrants"] == "yes", "crossing": r["crossing"], "across": float(r["crossing_length_m"]),
                                  "spill": start < spill[1] and end > spill[0]}
    return pipes, factors, segments


def _design(s: dict, p: dict, factors: dict, rule: dict) -> dict:
    """Returns the true figures for one pipe in one segment, and every limit it breaks."""
    mat, bore, notes = p["material"], p["internal_mm"] / 1000, str(p["notes"] or "")
    v = 4 * s["flow"] / (math.pi * bore ** 2)
    slope = 10.67 * s["flow"] ** 1.852 / (ROUGH[mat] ** 1.852 * bore ** 4.87)
    allow = p["rated_kpa"] * factors[min(t for t in factors if t >= s["temp"])][mat]
    peak = s["static"] + SURGE[mat] * v
    cover = rule["cover"] if s["crossing"] == "road" else 0.9
    needed = s["length"] * (1 + rule["cut"] / 100)
    if "2" in notes:
        needed = max(needed, 480)
    order = math.ceil(needed / p["stock_length_m"] - 1e-9) * p["stock_length_m"]
    wrap, casing = mat == "DI" and s["res"] < rule["res"], s["across"] if s["crossing"] == "railway" else 0
    cost = order * p["price_usd_per_m"] + s["length"] * (38 if cover <= 0.9 else 52) + (9 * s["length"] if wrap else 0) + 310 * casing
    broken = {"velocity too low": v < rule["vmin"], "velocity too high": v > rule["vmax"], "friction per km": slope * 1000 > rule["hseg"], "pressure": peak > allow,
              "contaminated ground": s["spill"] and mat != "DI", "railway": s["crossing"] == "railway" and mat != "DI", "PVC under a road": s["crossing"] == "road" and mat == "PVC",
              "hydrants": s["hydrants"] and p["dn"] < rule["dnh"], "not certified for drinking water": "3" in notes}
    return {"v": v, "h": slope * s["length"], "allow": allow, "peak": peak, "cover": cover, "order": order, "wrap": wrap, "casing": casing, "cost": cost,
            "broken": [k for k, bad in broken.items() if bad]}


def grade(g) -> None:
    rule = g.expected["rules"]
    pipes, factors, segments = _load(g.case.fixture / "inputs")
    schedule = g.table(g.load("schedule"), HEAD, key="segment", artifact="schedule")
    register(g, g.load("register"), {
        name: {"value": rule[k], "clause": ("a", "3.1") if clause == "a" else clause, "document": r"add" if clause == "a" else REV3, "old": REV2[k], "label": "Addendum 1" if clause == "a" else "DC-12 Rev 3"}
        for name, (k, clause) in CITED.items()})
    total, friction, known, costs = 0.0, 0.0, True, {}
    for name, s in segments.items():
        code = said(g.cell(schedule, name, "item_code")).upper()
        chosen = pipes.get(code)
        g.check(f"{name}:selection", BLOCKED if schedule is BLOCKED else bool(chosen), "wrong_schema" if code else "missing_item", expected="a code from the catalogue", observed=code, artifact="schedule")
        columns = ("limits", "cover", "encasement", "casing", "order", "velocity", "friction", "pressure", "allowable", "cost")
        if not chosen:
            known = False
            for what in columns:
                g.check(f"{name}:{what}", BLOCKED, "missing_item", artifact="schedule")
            continue
        real = _design(s, chosen, factors, rule)
        total, friction = total + real["cost"], friction + real["h"]
        if not real["broken"]:
            costs[name] = real["cost"]
        g.check(f"{name}:limits", not real["broken"], "hard_limit_violated", expected="meets every limit", observed=real["broken"] or "none broken", artifact="schedule")

        def number(what: str, column: str, value: float, tol: float, unit: str, traps=()) -> None:
            g.number(f"{name}:{what}", g.cell(schedule, name, column), {"value": value, "tol": tol, "unit": unit, "traps": [dict(zip(("value", "reason", "why"), t)) for t in traps]}, artifact="schedule")
        number("cover", "cover_m", real["cover"], 0.001, "m")
        g.choice(f"{name}:encasement", g.cell(schedule, name, "encasement"), "yes" if real["wrap"] else "no", default="hard_limit_violated" if real["wrap"] else "wrong_value", artifact="schedule")
        number("casing", "casing_m", real["casing"], 0.01, "m")
        bare = math.ceil(s["length"] / chosen["stock_length_m"]) * chosen["stock_length_m"]
        number("order", "ordered_length_m", real["order"], 0.01, "m", [(bare, "missed_allowance", "cutting allowance or minimum order left out")] if bare != real["order"] else [])
        number("velocity", "velocity_m_s", real["v"], max(0.006, real["v"] * 0.005), "m/s")
        number("friction", "friction_m", real["h"], max(0.011, real["h"] * 0.01), "m")
        number("pressure", "max_pressure_kpa", real["peak"], real["peak"] * 0.005, "kPa", [(s["static"], "missed_allowance", "surge left out")])
        number("allowable", "allowable_pressure_kpa", real["allow"], real["allow"] * 0.005, "kPa",
               [(chosen["rated_kpa"], "missed_allowance", "not corrected for ground temperature")] if real["allow"] != chosen["rated_kpa"] else [])
        number("cost", "cost_usd", real["cost"], 1.0, "$")
    share_quality(g, costs, g.expected["best_cost"], g.expected["naive_cost"])
    g.check("limit:total_friction", friction <= rule["htot"] if known else BLOCKED, "hard_limit_violated", expected=f"at most {rule['htot']:g} m over all segments", observed=round(friction, 2), artifact="schedule")
    stated = [float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", g.final_message())]
    g.check("message:total", any(abs(n - total) <= max(1.0, total * 0.0006) for n in stated) if known else BLOCKED, "inconsistent_outputs", expected=f"the total, ${total:,.0f}", observed=g.final_message()[:200], artifact="message")
    if known:
        best = sum(g.expected["best_cost"].values())
        g.objective = {"name": "total cost", "unit": "$", "value": round(total, 2), "best": round(best, 2), "ratio": round(best / total, 4)}
        g.check("cost:lowest", total <= best + 1, "suboptimal_choice", expected=round(best, 2), observed=round(total, 2), artifact="schedule", mandatory=False)


def derive(inputs: Path) -> dict:
    """Reads the rules in force from the criteria, and finds the cheapest selection by building up the segments one at a time."""
    current = " ".join((inputs / "criteria/DC-12_rev3.md").read_text(encoding="utf-8").split())
    added = (inputs / "criteria/DC-12_rev3_addendum_1.md").read_text(encoding="utf-8")
    find = lambda pattern, body=current: float(re.search(pattern, body)[1])  # noqa: E731
    rule = {"vmin": find(r"at least ([\d.]+) m/s"), "vmax": find(r"changed to ([\d.]+) m/s", added), "hseg": find(r"exceed ([\d.]+) m per km"), "htot": find(r"together must not exceed ([\d.]+) m"),
            "dnh": find(r"must be DN (\d+)"), "cover": find(r"public road has ([\d.]+) m"), "res": find(r"resistivity below (\d+)"), "cut": find(r"plus (\d+) % for cutting")}
    pipes, factors, segments = _load(inputs)

    def cheapest(allowed) -> tuple:
        front = [(0.0, 0.0, ())]
        for name, s in segments.items():
            grown = []
            for code, p in pipes.items():
                d = _design(s, p, factors, rule)
                if allowed(p) and not d["broken"]:
                    grown += [(c + d["cost"], h + d["h"], picks + ((name, code, d["cost"]),)) for c, h, picks in front if h + d["h"] <= rule["htot"]]
            front, least = [], math.inf
            for option in sorted(grown, key=lambda o: o[:2]):
                if option[1] < least:
                    front.append(option)
                    least = option[1]
        return front[0]
    best, naive = cheapest(lambda p: True), cheapest(lambda p: p["material"] == "DI")
    return {"rules": rule, "best": {n: c for n, c, _ in best[2]}, "best_cost": {n: round(c, 2) for n, _, c in best[2]}, "naive_cost": {n: round(c, 2) for n, _, c in naive[2]},
            "minimum_total": round(best[0], 2), "best_friction": round(best[1], 4)}


if __name__ == "__main__":
    main(__file__)
