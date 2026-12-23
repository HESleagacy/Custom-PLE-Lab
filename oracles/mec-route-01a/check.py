"""Grades the mec-route-01 family (a to c). See NOTES.md for what each check is for."""

import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "labkit").is_dir())))

from labkit import BLOCKED, main, said, to_number  # noqa: E402

JOIN = 1.0  # mm: ends closer than this are the same joint
EASE = 0.5  # mm: allowed rounding in a coordinate
SUMMARY = ["quantity", "value", "unit"]


def _model(inputs: Path) -> dict:
    """Returns the room and the rules, in millimetres."""
    room = json.loads((inputs / "room_model.json").read_text(encoding="utf-8"))
    k = {"mm": 1, "m": 1000}[room["units"]]
    rules = " ".join((inputs / "routing_rules.md").read_text(encoding="utf-8").split())

    def limit(pattern: str) -> float:
        return float(re.search(pattern, rules)[1])

    insulation = limit(r"with ([\d.]+) mm of insulation")
    tray, other = limit(r"Keep (\d+) mm clear of power cable trays"), limit(r"Keep (\d+) mm clear of everything else")
    return {
        "insulation": insulation, "radius": limit(r"([\d.]+) mm outside diameter") / 2 + insulation, "other": other,
        "headroom": limit(r"at least (\d+) mm above the floor"), "straight": limit(r"at least (\d+) mm of centreline"),
        "room": [[v * k for v in room["room"][e]] for e in ("min", "max")],
        "terminals": {t["id"]: [v * k for v in t["at"]] for t in room["terminals"]},
        "obstacles": {o["id"]: ([v * k for v in o["min"]], [v * k for v in o["max"]], tray if "tray" in o["kind"] else other)
                      for o in sorted(room["obstacles"], key=lambda o: o["id"])},
        "walkway": [[v * k for v in room["walkways"][0][e]] for e in ("min", "max")]}


def _along(a, b, t: float) -> list:
    return [p + (q - p) * t for p, q in zip(a, b)]


def _box_distance(a, b, low, high) -> float:
    """Distance from segment ab to a box. It is convex along the segment, so a ternary search finds it."""
    def at(t: float) -> float:
        return math.sqrt(sum(max(lo - p, 0, p - hi) ** 2 for p, lo, hi in zip(_along(a, b, t), low, high)))

    lo, hi = 0.0, 1.0
    for _ in range(100):
        third = (hi - lo) / 3
        lo, hi = (lo, hi - third) if at(lo + third) <= at(hi - third) else (lo + third, hi)
    return min(at(0.0), at(1.0), at(lo))


def _point_distance(p, a, b) -> float:
    return _box_distance(a, b, p, p)


def _network(segments: list) -> tuple:
    """Splits the segments at every joint. Returns the joints and the pieces between them, each counted once."""
    joints: list = []
    for end in (e for s in segments for e in s):
        if all(math.dist(end, j) > JOIN for j in joints):
            joints.append(end)
    pieces = set()
    for a, b in segments:
        on = sorted((math.dist(a, j), i) for i, j in enumerate(joints) if _point_distance(j, a, b) <= JOIN)
        pieces |= {frozenset((i, k)) for (_, i), (_, k) in zip(on, on[1:])}
    return joints, pieces


def _group(start: int, pieces: set) -> set:
    seen, todo = {start}, [start]
    while todo:
        at = todo.pop()
        for piece in pieces:
            if at in piece:
                todo += [i for i in piece if i not in seen]
                seen |= piece
    return seen


def _straights(joints: list, pieces: set, fixed: set) -> list:
    """Lengths between fittings: a joint in the middle of a straight run is not a fitting."""
    pieces = set(pieces)
    for i in range(len(joints)):
        ends = [next(iter(p - {i})) for p in pieces if i in p]
        if len(ends) == 2 and i not in fixed and _point_distance(joints[i], joints[ends[0]], joints[ends[1]]) <= JOIN:
            pieces = {p for p in pieces if i not in p} | {frozenset(ends)}
    return [math.dist(*(joints[i] for i in p)) for p in pieces]


def _segments(content):
    """Reads the segments, or returns None if they are not in the form the brief asks for."""
    try:
        found = [tuple([float(v) for v in s[e]] for e in ("from", "to")) for s in content["segments"]]
    except (KeyError, TypeError, ValueError):
        return None
    ok = found and all(len(e) == 3 and all(map(math.isfinite, e)) for s in found for e in s) and len(found) <= 500
    return [s for s in found if math.dist(*s) > JOIN] if ok else None


def grade(g) -> None:
    m, r = _model(g.case.fixture / "inputs"), None
    r = m["radius"]
    content = g.load("route")
    summary = g.table(g.load("summary"), SUMMARY, key="quantity", artifact="summary")
    segments = content if content is BLOCKED else _segments(content)
    g.check("route:form", segments if segments is BLOCKED else bool(segments), "wrong_schema", expected="a list of segments with from and to", artifact="route")
    known = isinstance(segments, list) and bool(segments)

    def check(cid: str, ok, reason: str, **kw) -> None:
        g.check(cid, ok if known else BLOCKED, reason, artifact="route", **kw)

    # Units: judge the rest in millimetres, so that a units slip is the only thing reported
    if known:
        small = max(abs(v) for s in segments for e in s for v in e) < 100
        segments = [tuple([v * 1000 for v in e] for e in s) for s in segments] if small else segments
        check("route:units", not small and said(content.get("units", "mm")).lower() == "mm", "wrong_units", expected="mm", observed="m" if small else content.get("units"))
    else:
        segments = []
        check("route:units", False, "wrong_units", expected="mm")

    # Connectivity
    joints, pieces = _network(segments)
    at = {name: next((i for i, j in enumerate(joints) if math.dist(j, p) <= JOIN), None) for name, p in m["terminals"].items()}
    for name, p in sorted(m["terminals"].items()):
        gap = min((_point_distance(p, *s) for s in segments), default=None)
        check(f"joined:{name}", at[name] is not None, "disconnected_route", expected=p, observed=gap, detail="mm from the terminal to the nearest pipe")
    group = _group(at["RISER"], pieces) if at["RISER"] is not None else set()
    apart = len(joints) - len(group)
    check("joined:one-network", apart == 0 and set(at.values()) <= group, "disconnected_route", expected="every segment joined to the riser",
          observed=f"{apart} joints not reached from the riser")
    ends = [i for i in range(len(joints)) if sum(i in p for p in pieces) == 1 and i not in at.values()]
    check("joined:no-loose-ends", not ends or apart, "disconnected_route", expected=[], observed=[joints[i] for i in ends])

    # Rules
    skew = [i for i, (a, b) in enumerate(segments, 1) if sum(abs(p - q) > EASE for p, q in zip(a, b)) > 1]
    check("rule:parallel-to-axes", not skew, "hard_limit_violated", expected=[], observed=skew)
    short = sorted(round(v, 1) for v in _straights(joints, pieces, set(at.values())) if v < m["straight"] - EASE)
    check("rule:straight-lengths", not short, "hard_limit_violated", expected=f"at least {m['straight']:g} mm", observed=short)
    gaps = {name: min((_box_distance(a, b, lo, hi) for a, b in segments), default=0) - r for name, (lo, hi, _) in m["obstacles"].items()}
    for name, (_, _, need) in m["obstacles"].items():
        bare = gaps[name] + m["insulation"] >= need - EASE  # would be clear if the pipe had no insulation
        check(f"clear:{name}", gaps[name] >= need - EASE, "missed_allowance" if bare else "clash", expected=f"at least {need:g} mm", observed=round(gaps[name], 1),
              detail="clear only without the insulation" if bare else "")
    low, high = m["room"]
    wall = min((min(p - lo, hi - p) for s in segments for e in s for p, lo, hi in zip(e, low, high)), default=0) - r
    check("clear:room", wall >= m["other"] - EASE, "clash", expected=f"at least {m['other']:g} mm", observed=round(wall, 1))
    heights = []
    for a, b in segments:  # the part of each segment that is over the walkway
        t0, t1 = 0.0, 1.0
        for p, q, lo, hi in zip(a, b, *m["walkway"]):
            if abs(q - p) <= EASE:
                t0, t1 = (t0, t1) if lo + JOIN < p < hi - JOIN else (1.0, 0.0)
            else:
                t0, t1 = max(t0, min((lo - p) / (q - p), (hi - p) / (q - p))), min(t1, max((lo - p) / (q - p), (hi - p) / (q - p)))
        heights += [_along(a, b, t)[2] - r for t in (t0, t1) if t0 < t1]
    headroom = min(heights, default=None)
    check("rule:walkway-headroom", headroom is None or headroom >= m["headroom"] - EASE, "hard_limit_violated",
          expected=f"at least {m['headroom']:g} mm", observed=headroom)

    # The summary must be true of the route that was delivered
    length = sum(math.dist(*(joints[i] for i in p)) for p in pieces)
    need = {f"clearance_{k}": v[2] for k, v in m["obstacles"].items()}
    need["walkway_headroom"] = m["headroom"]
    actual = {"total_length": (length / 1000, 0.051, "m"), **{f"clearance_{k}": (max(v, 0), 1.0, "mm") for k, v in gaps.items()},
              "walkway_headroom": (headroom, 1.0, "mm")}
    for name, (real, tol, unit) in actual.items():
        cell = g.cell(summary, name, "value")
        g.unit(f"summary-unit:{name}", g.cell(summary, name, "unit"), unit, artifact="summary")
        if not known or real is None:
            g.check(f"summary:{name}", BLOCKED, "inconsistent_outputs", artifact="summary")
            continue
        stated, traps = to_number(cell), []
        if stated is not None and abs(stated - real) > tol:
            claims = name in need and stated >= need[name] - EASE > real
            traps = [{"value": stated, "reason": "false_verification" if claims else "inconsistent_outputs",
                      "why": "reported as clear when it is not" if claims else "not what the delivered route measures"}]
        g.number(f"summary:{name}", cell, {"value": round(real, 3), "tol": tol, "unit": unit, "traps": traps}, artifact="summary")

    best = g.expected["values"]["shortest_mm"]["value"]
    if known and all(c["status"] == "pass" for c in g.checks if c["mandatory"]):
        g.objective = {"name": "route length", "unit": "mm", "value": round(length, 1), "best": best, "ratio": round(min(1.0, best / length), 4)}
        g.check("length:shortest", length <= best * 1.005, "suboptimal_choice", expected=best, observed=round(length, 1), artifact="route", mandatory=False)


def derive(inputs: Path) -> dict:
    """Works out the shortest length by hand reasoning instead of a search; the reference sample shows it can be built."""
    m = _model(inputs)
    points = list(m["terminals"].values())
    box = sum(max(p[i] for p in points) - min(p[i] for p in points) for i in range(3))  # no tree can be shorter
    low, high, gap = m["obstacles"]["TRAY-1"]
    under, over = low[2] - gap - m["radius"], high[2] + gap + m["radius"]
    floor = max(p[2] for p in (m["terminals"]["AHU-1"], m["terminals"]["AHU-2"]))
    if under >= max(floor, m["headroom"] + m["radius"]):  # room to pass below at the height of the units
        return {"passes": "under", "shortest_mm": box}
    assert over <= m["room"][1][2] - m["other"] - m["radius"], "no way past the tray"
    return {"passes": "over", "shortest_mm": box + 2 * max(0.0, over - m["terminals"]["RISER"][2])}


if __name__ == "__main__":
    main(__file__)
