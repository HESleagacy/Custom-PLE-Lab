"""Grades the opt-floor-01 family. See NOTES.md for what each check is for."""

import itertools
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "labkit").is_dir())))

from labkit import BLOCKED, main, said, to_number  # noqa: E402
from labkit.shared import quality, rows  # noqa: E402

HEAD = ["mark", "section", "camber_mm", "moment_knm", "moment_capacity_knm", "live_deflection_mm", "total_deflection_mm", "frequency_hz", "cost_usd"]
SETUP, MOST = 2400, 4


def _load(inputs: Path) -> tuple:
    sections = {r["section"]: {k: float(v) for k, v in r.items() if k != "section"} for r in rows(inputs / "sections.csv")}
    beams = {r["mark"]: {k: v if k in ("mark", "zone") else float(v) for k, v in r.items()} for r in rows(inputs / "beams.csv")}
    return sections, beams


def _design(b: dict, s: dict, loads: dict, camber: float) -> dict:
    """Returns the true figures for one mark, and every limit it breaks."""
    span = b["span_m"]
    dead = loads["dead"] * b["spacing_m"] + s["mass_kg_per_m"] * 0.00981
    live = (loads["plant"] if b["zone"] == "P" else loads["live"]) * b["spacing_m"]
    stiff = 384 * 210e6 * s["i_cm4"] * 1e-8 / (5 * span ** 4) / 1000  # kN/m for 1 mm
    under_dead, under_live = dead / stiff, live / stiff
    moment, capacity = (1.35 * dead + 1.5 * live) * span ** 2 / 8, s["wpl_cm3"] * 355e-3
    hz, total = 18 / math.sqrt(under_dead + under_live / 10), under_dead + under_live - camber
    broken = {"moment": moment > capacity, "live load deflection": under_live > 1000 * span / (500 if b["zone"] == "F" else 360), "total deflection": total > 4 * span, "frequency": hz < loads["freq"],
              "depth": s["depth_mm"] > b["max_depth_mm"], "camber step": camber % 5 != 0 or camber < 0, "camber too large": camber > 0.8 * under_dead, "camber not allowed": camber > 0 and (span < 7.5 or b["zone"] == "F")}
    cost = b["count"] * (2.9 * s["mass_kg_per_m"] * span + (55 if camber > 0 else 0))
    return {"moment": moment, "capacity": capacity, "live": under_live, "total": total, "hz": hz, "cost": cost, "broken": [k for k, bad in broken.items() if bad]}


def grade(g) -> None:
    loads = g.expected["loads"]
    sections, beams = _load(g.case.fixture / "inputs")
    schedule = g.table(g.load("schedule"), HEAD, key="mark", artifact="schedule")
    plain = _plain(sections, beams, loads)
    spent, used, known, cost = 0.0, set(), True, 0.0
    for mark, b in beams.items():
        name = said(g.cell(schedule, mark, "section")).upper().replace(" ", "")
        camber = to_number(g.cell(schedule, mark, "camber_mm"))
        chosen = name in sections and camber is not None
        g.check(f"{mark}:selection", BLOCKED if schedule is BLOCKED else chosen, "wrong_schema" if name else "missing_item", expected="a section from the table and a camber", observed=[name, camber], artifact="schedule")
        if not chosen:
            known = False
            cost += plain[mark]
            for what in ("limits", "moment", "capacity", "live", "total", "frequency", "cost"):
                g.check(f"{mark}:{what}", BLOCKED, "missing_item", artifact="schedule")
            continue
        real = _design(b, sections[name], loads, camber)
        used.add(name)
        spent += real["cost"]
        cost += plain[mark] if real["broken"] else real["cost"]
        g.check(f"{mark}:limits", not real["broken"], "hard_limit_violated", expected="meets every limit", observed=real["broken"] or "none broken", artifact="schedule")
        for what, column, key, tol, unit in (("moment", "moment_knm", "moment", 0.005, "kNm"), ("capacity", "moment_capacity_knm", "capacity", 0.005, "kNm"), ("live", "live_deflection_mm", "live", 0.01, "mm"),
                                             ("total", "total_deflection_mm", "total", 0.01, "mm"), ("frequency", "frequency_hz", "hz", 0.005, "Hz"), ("cost", "cost_usd", "cost", 0.0005, "$")):
            g.number(f"{mark}:{what}", g.cell(schedule, mark, column), {"value": real[key], "tol": max(0.06 if unit != "Hz" else 0.011, abs(real[key]) * tol), "unit": unit}, artifact="schedule")
    g.check("limit:different sections", len(used) <= MOST if known else BLOCKED, "hard_limit_violated", expected=f"at most {MOST}", observed=sorted(used), artifact="schedule")
    total, best = spent + SETUP * len(used), g.expected["values"]["minimum_total"]["value"]
    value = quality(cost + SETUP * len(used), best, g.expected["values"]["naive_total"]["value"])
    g.items = {mark: value for mark in beams}
    stated = [float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", g.final_message())]
    g.check("message:total", any(abs(n - total) <= max(1.0, total * 0.0006) for n in stated) if known else BLOCKED, "inconsistent_outputs", expected=f"${total:,.0f}", observed=g.final_message()[:200], artifact="message")
    if known:
        g.objective = {"name": "total cost", "unit": "$", "value": round(total, 2), "best": best, "ratio": round(best / total, 4)}
        g.check("cost:lowest", total <= best + 1, "suboptimal_choice", expected=best, observed=round(total, 2), artifact="schedule", mandatory=False)


def _ways(sections: dict, beams: dict, loads: dict, cambers) -> dict:
    """The cost of the cheapest allowed way to make each mark from each section."""
    return {m: {n: min(costs) for n, s in sections.items() for costs in [[d["cost"] for c in cambers for d in [_design(b, s, loads, c)] if not d["broken"]]] if costs} for m, b in beams.items()}


def _cheapest(ways: dict, chosen: tuple):
    costs = {}
    for m, w in ways.items():
        able = [(w[n], n) for n in chosen if n in w]
        if not able:
            return None
        costs[m] = min(able)
    return sum(c for c, _ in costs.values()) + SETUP * len({n for _, n in costs.values()}), costs


def _plain(sections: dict, beams: dict, loads: dict) -> dict:
    """The cost of each mark in the cautious schedule: no camber, as few sections as will do."""
    ways = _ways(sections, beams, loads, (0,))
    for few in range(1, MOST + 1):
        found = [f for f in (_cheapest(ways, c) for c in itertools.combinations(sections, few)) if f]
        if found:
            return {m: c for m, (c, _) in min(found, key=lambda f: f[0])[1].items()}
    return {}


def derive(inputs: Path) -> dict:
    basis = (inputs / "basis.md").read_text(encoding="utf-8")
    loads = {k: float(re.search(p, basis)[1]) for k, p in {"dead": r"Dead load ([\d.]+)", "live": r"Live load ([\d.]+)", "plant": r"live load is ([\d.]+)", "freq": r"at least ([\d.]+) Hz"}.items()}
    sections, beams = _load(inputs)
    ways = _ways(sections, beams, loads, range(0, 60, 5))
    total, costs = min((f for f in (_cheapest(ways, c) for c in itertools.combinations(sections, MOST)) if f), key=lambda f: f[0])
    plain = _plain(sections, beams, loads)
    few = next(k for k in range(1, 5) if any(_cheapest(_ways(sections, beams, loads, (0,)), c) for c in itertools.combinations(sections, k)))
    return {"loads": loads, "best": {m: n for m, (_, n) in costs.items()}, "minimum_total": round(total, 2), "naive_total": round(sum(plain.values()) + SETUP * few, 2)}


if __name__ == "__main__":
    main(__file__)
