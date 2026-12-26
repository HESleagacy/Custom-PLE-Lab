"""Grades the bim-pipes-01 family. See NOTES.md for what each check is for."""

import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "labkit").is_dir())))

from labkit import BLOCKED, ifc, main, to_number  # noqa: E402
from labkit.shared import rows, share_quality  # noqa: E402

HEAD = ["service", "length_m", "bends", "least_clearance_mm", "cost_usd"]
STRUCTURE, TRAY, ZONE = ("IFCWALL", "IFCCOLUMN", "IFCBEAM", "IFCDUCTSEGMENT"), "IFCCABLECARRIERSEGMENT", "IFCBUILDINGELEMENTPROXY"
JOIN, SLACK = 0.002, 0.001  # metres: how far apart two ends may be, and what rounding to the millimetre may take from a clearance
RULES = {"structure": r"at least (\d+) mm from walls", "tray": r"at least (\d+) mm from cable trays", "service": r"at least (\d+) mm between runs", "headroom": r"at least ([\d.]+) m above", "near": r"within ([\d.]+) m in plan",
         "roof": r"stays below ([\d.]+) m"}


def _services(inputs: Path) -> dict:
    return {r["service"]: {"radius": float(r["insulated_diameter_mm"]) / 2000, "least": float(r["least_run_m"]), "price": float(r["price_per_m"]), "bend": float(r["price_per_bend"]),
                           "ends": tuple(tuple(float(r[f"{end}_{k}_m"]) for k in "xyz") for end in ("start", "end"))} for r in rows(inputs / "services.csv")}


def _box(solid) -> tuple:
    """The low and high corner of an object that stands square to the axes."""
    reach = [sum(size / 2 * abs(axis[k]) for size, axis in zip(solid.size, solid.axes)) for k in range(3)]
    return tuple(min(a, b) - r for a, b, r in zip(solid.start, solid.end, reach)), tuple(max(a, b) + r for a, b, r in zip(solid.start, solid.end, reach))


def _run_box(run: tuple, radius: float) -> tuple:
    return tuple(min(a, b) - radius for a, b in zip(*run)), tuple(max(a, b) + radius for a, b in zip(*run))


def _clearance(a: tuple, b: tuple) -> float:
    """The largest of the gaps along x, y and z. Negative if the boxes overlap."""
    return max(max(b[0][k] - a[1][k], a[0][k] - b[1][k]) for k in range(3))


def _path(runs: list, start: tuple, end: tuple):
    """The points passed from start to end, whatever the order and direction of the runs, or None if they do not join up."""
    left, at, points = list(runs), start, [start]
    while left:
        found = next(((r, r[1 - i]) for r in left for i in (0, 1) if math.dist(r[i], at) <= JOIN), None)
        if found is None:
            return None
        left.remove(found[0])
        at = found[1]
        points.append(at)
    return points if math.dist(at, end) <= JOIN else None


def _way(run: tuple):
    """The direction of a run along an axis, such as (0, -1, 0), or None if it runs askew."""
    moved = [b - a for a, b in zip(*run)]
    along = [k for k in range(3) if abs(moved[k]) > JOIN]
    return tuple((moved[k] > 0) - (moved[k] < 0) if k in along else 0 for k in range(3)) if len(along) == 1 else None


def _straights(points: list) -> list:
    """The straight runs of a path. A run drawn in several pieces counts as one."""
    out = []
    for run in zip(points, points[1:]):
        if out and _way(run) and _way(out[-1]) == _way(run):
            out[-1] = (out[-1][0], run[1])
        else:
            out.append(run)
    return out


def _low(run: tuple, s: dict, rules: dict) -> bool:
    """True if a run breaks the headroom rule."""
    if min(run[0][2], run[1][2]) - s["radius"] >= rules["headroom"] - SLACK:
        return False
    return not any(all(math.dist(p[:2], end[:2]) <= rules["near"] + SLACK for p in run) for end in s["ends"])


def grade(g) -> None:
    inputs, rules = g.case.fixture / "inputs", g.expected["rules"]
    services, hall = _services(inputs), [(s.kind, s.name, _box(s)) for s in ifc.read((inputs / "hall.ifc").read_bytes())]
    model = g.load("pipes")
    summary = g.table(g.load("summary"), HEAD, key="service", artifact="summary")
    drawn, strange = {name: [] for name in services}, []
    for s in model or []:
        owner = next((n for n in (s.name.rpartition("-")[0].upper(), s.system.upper()) if n in drawn), None)
        (drawn[owner] if owner and s.kind == "IFCPIPESEGMENT" else strange).append(s)
    g.check("model:only pipes", BLOCKED if model is BLOCKED else not strange, "wrong_schema", expected="pipe segments of the five services", observed=[f"{s.kind} {s.name}" for s in strange[:5]] or "nothing else", artifact="pipes")
    boxes = {name: [_run_box((s.start, s.end), services[name]["radius"]) for s in found] for name, found in drawn.items()}
    costs = {}
    for name, s in services.items():
        runs, r = [(p.start, p.end) for p in drawn[name]], s["radius"]
        points = _path(runs, *s["ends"]) if runs else None

        def judge(what: str, ok, reason: str, expected, observed, placed: bool = True) -> bool:
            """Checks the drawn runs. Where a route does not lead from start to end, its clearances mean nothing and stay unknown."""
            unknown = "no runs were drawn" if not runs else "the route does not join up" if placed and points is None else ""
            return g.check(f"{name}:{what}", BLOCKED if unknown else ok, reason, expected=expected, observed=observed, detail=unknown, artifact="pipes")

        g.check(f"{name}:drawn", BLOCKED if model is BLOCKED else bool(runs) and all(p.shape == "round" for p in drawn[name]), "missing_item" if not runs else "wrong_schema", expected="runs drawn as extruded circles", observed=f"{len(runs)} runs", artifact="pipes")
        far = min((math.dist(p, s["ends"][0]) for run in runs for p in run), default=0.0)
        judge("joined", points is not None, "wrong_units" if far > 900 else "disconnected_route", "one line from start to end", "joined" if points else f"nearest end {far:.3f} m from the start" if far > JOIN else "a gap, or a loose end", placed=False)
        names = [p.name.upper() for p in drawn[name]]
        judge("system", all(p.system.upper() == name for p in drawn[name]) and sorted(names) == sorted(f"{name}-{n + 1}" for n in range(len(names))), "wrong_schema", f"{name}-1 and on, in the system {name}",
              sorted({f"{p.name} in {p.system or 'no system'}" for p in drawn[name]})[:4], placed=False)
        judge("size", all(p.size and abs(p.size[0] - r) <= 0.0006 for p in drawn[name]), "wrong_value", f"{2000 * r:g} mm", sorted({round(2000 * p.size[0], 1) for p in drawn[name] if p.size}), placed=False)
        straight = _straights(points) if points else runs
        ways = [_way(run) for run in straight]
        turned_back = any(a and b and a == tuple(-c for c in b) for a, b in zip(ways, ways[1:]))
        short = [round(math.dist(*run), 3) for run in straight if math.dist(*run) < s["least"] - SLACK]
        judge("runs", None not in ways and not short and not turned_back, "hard_limit_violated", f"along an axis, at least {s['least']} m each", "a run at an angle" if None in ways else f"runs of {short} m" if short else "it turns back on itself" if turned_back else "they are")
        near = {kind: [(round(_clearance(box, b), 4), f"{name}-{n + 1}", other) for n, box in enumerate(boxes[name]) for k, other, b in hall if k in kind] for kind in (STRUCTURE, (TRAY,), (ZONE,))}
        over = [other for box in boxes[name] for k, other, b in hall if k == TRAY and box[1][2] > b[1][2] and all(max(b[0][i] - box[1][i], box[0][i] - b[1][i]) < -SLACK for i in (0, 1))]
        for what, kind, least in (("structure", STRUCTURE, rules["structure"] / 1000), ("trays", (TRAY,), rules["tray"] / 1000), ("zones", (ZONE,), 0.0)):
            close = sorted(n for n in near[kind] if n[0] < least - SLACK)
            above = over if what == "trays" else []
            judge(what, not close and not above, "clash" if close else "hard_limit_violated", f"{1000 * least:g} mm clear", [f"{c[1]}: {1000 * c[0]:.0f} mm from {c[2]}" for c in close[:3]] or [f"above {o}" for o in above] or "clear")
        low = [f"underside at {min(run[0][2], run[1][2]) - r:.3f} m" for run in straight if _low(run, s, rules)]
        judge("headroom", not low and all(b[1][2] <= rules["roof"] + SLACK for b in boxes[name]), "hard_limit_violated", f"between {rules['headroom']} m and {rules['roof']} m", low[:3] or "it is")
        others = sorted((round(_clearance(a, b), 4), other) for other in services if other != name for a in boxes[name] for b in boxes[other])
        judge("others", not others or others[0][0] >= rules["service"] / 1000 - SLACK, "clash", f"{rules['service']:g} mm from other services", f"{1000 * others[0][0]:.0f} mm from {others[0][1]}" if others else "no other service")
        # the figures the summary gives, against the model as delivered
        length = sum(math.dist(*run) for run in straight)
        bends, least = max(0, len(straight) - 1), min((n[0] for kind in (STRUCTURE, (TRAY,)) for n in near[kind]), default=0.0) * 1000
        cost = s["price"] * length + s["bend"] * bends
        for what, column, value, tol, unit in (("length", "length_m", length, 0.011, "m"), ("bends", "bends", bends, 0.01, ""), ("cost", "cost_usd", cost, max(1.0, cost * 0.001), "$")):
            g.number(f"{name}:{what}", BLOCKED if points is None else g.cell(summary, name, column), {"value": round(value, 3), "tol": tol, "unit": unit}, artifact="summary")
        said = to_number(g.cell(summary, name, "least_clearance_mm"))
        g.check(f"{name}:clearance", BLOCKED if points is None or summary is BLOCKED else said is not None and abs(said - least) <= 2, "missing_item" if said is None else "false_verification" if said > least else "wrong_value", expected=f"{least:.0f} mm", observed=said, artifact="summary")
        if all(c["status"] == "pass" for c in g.checks if c["id"].startswith(f"{name}:") and c["artifact"] == "pipes"):
            costs[name] = cost
    share_quality(g, costs, g.expected["best"], g.expected["plain"])
    total, best = sum(costs.values()), sum(g.expected["best"].values())
    stated = [float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", g.final_message())]
    whole = len(costs) == len(services)
    g.check("message:total", any(abs(n - total) <= max(1.0, total * 0.001) for n in stated) if whole else BLOCKED, "inconsistent_outputs", expected=f"${total:,.0f}", observed=g.final_message()[:200], artifact="message")
    if whole:
        g.objective = {"name": "total cost", "unit": "$", "value": round(total, 2), "best": round(best, 2), "ratio": round(best / total, 4)}
        g.check("cost:lowest", total <= best * 1.002, "suboptimal_choice", expected=round(best, 2), observed=round(total, 2), artifact="pipes", mandatory=False)


def derive(inputs: Path) -> dict:
    """The rules, and what the services would cost in an empty hall: no design can be cheaper."""
    basis = (inputs / "basis.md").read_text(encoding="utf-8")
    bound = 0.0
    for s in _services(inputs).values():
        moved = [abs(a - b) for a, b in zip(*s["ends"])]
        bound += s["price"] * sum(moved) + s["bend"] * (sum(m > 0 for m in moved) - 1)
    return {"rules": {k: float(re.search(p, basis)[1]) for k, p in RULES.items()}, "empty_hall_cost": round(bound, 2)}


if __name__ == "__main__":
    main(__file__)
