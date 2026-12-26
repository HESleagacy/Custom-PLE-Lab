"""Grades the chk-sewer-01 family. See NOTES.md for what each check is for."""

import contextlib
import io
import itertools
import math
import re
import runpy
import sys
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "labkit").is_dir())))

from labkit import BLOCKED, main, to_number  # noqa: E402
from labkit.shared import quality, rows  # noqa: E402

HEAD = ["reach", "diameter_mm", "invert_up_m", "invert_down_m", "slope", "capacity_l_s", "full_velocity_m_s", "cost_usd"]
PRICE = {200: 38, 250: 47, 300: 60, 375: 84, 450: 112}
LEAST = {200: 0.0040, 250: 0.0030, 300: 0.0024, 375: 0.0018, 450: 0.0014}
DEEPEST, FASTEST, PLACES = 4.5, 3.0, 1000  # the last: inverts are given to the millimetre


def _points(inputs: Path) -> list:
    return [(float(r["chainage_m"]), float(r["ground_m"]), float(r["inflow_l_s"])) for r in rows(inputs / "manholes.csv")]


def _full(size: int, slope: float) -> tuple:
    """Velocity in m/s and capacity in L/s of a full pipe."""
    d = size / 1000
    v = (d / 4) ** (2 / 3) * math.sqrt(max(slope, 0)) / 0.013
    return v, v * math.pi * d * d / 4 * 1000


def _reach(size: int, up: float, down: float, a: tuple, b: tuple, flow: float, before, limits: dict) -> dict:
    """The true figures of one reach and the rules it breaks. `before` is the diameter and crown that arrive from upstream.

    Capacity and velocity get 0.2 %, which is what rounding an invert to the millimetre can do. The rest is judged as the district's program does.
    """
    length, d, depth = b[0] - a[0], size / 1000, (a[1] - up, b[1] - down)
    slope = (up - down) / length
    v, cap = _full(size, slope)
    broken = {1: before is not None and size < before[0], 2: slope < LEAST[size] - 1e-6, 3: flow > 0.8 * cap * 1.002, 4: not limits["vmin"] * 0.998 <= v <= FASTEST * 1.002,
              5: min(depth) - d < limits["cover"] - 1e-6, 6: before is not None and up + d > before[1] + 1e-6, 8: max(depth) > DEEPEST + 1e-6}
    return {"slope": slope, "capacity": cap, "velocity": v, "cost": length * PRICE[size] + 46 * length * (d + 0.6) * sum(depth) / 2, "broken": [r for r, bad in broken.items() if bad]}


def _district(program: Path, profile: Path):
    """What the district's own program prints for the delivered file, or None if it cannot read that file."""
    said, argv = io.StringIO(), sys.argv
    sys.argv = [program.name, str(profile)]
    try:
        with contextlib.redirect_stdout(said):
            runpy.run_path(str(program), run_name="__main__")
    except Exception:  # whatever a malformed file makes it raise
        return None
    finally:
        sys.argv = argv
    return said.getvalue()


def _lines(text: str) -> list:
    return [" ".join(line.split()) for line in text.splitlines() if line.strip()]


def _log_fault(log: str, printed: str, digest: str) -> tuple:
    """Compares the delivered log with what the program prints for the delivered file. Lines around the output do no harm."""
    if digest not in log.lower():
        return ("stale_check", "it belongs to another version of the profile") if re.search(r"\b[0-9a-f]{64}\b", log, re.I) else ("missing_item", "no sha256 line")
    want, given = _lines(printed), _lines(log)
    left = iter(given)
    if all(line in left for line in want):
        return None, ""
    made_up = [line for line in given if re.match(r"(PASS|FAIL) rule|\d+ reaches", line) and line not in want]
    return ("false_verification", f"the program does not print {made_up[0]!r}") if made_up else ("missing_item", "part of the output is not there")


def grade(g) -> None:
    limits, points, inputs = g.expected["limits"], _points(g.case.fixture / "inputs"), g.case.fixture / "inputs"
    content, log = g.load("profile"), g.load("log")
    profile = g.table(content, HEAD, key="reach", artifact="profile")
    known, total, flow, before, end = True, 0.0, 0.0, None, None
    for n in range(len(points) - 1):
        name = f"R{n + 1}"
        flow += points[n][2]
        size, up, down = given = [to_number(g.cell(profile, name, c)) for c in HEAD[1:4]]
        usable = size in PRICE and all(v is not None and abs(v) < 1e4 for v in (up, down))
        g.check(f"{name}:given", BLOCKED if profile is BLOCKED else usable, "missing_item" if None in given else "hard_limit_violated", expected="one of the five diameters and two inverts", observed=given, artifact="profile")
        if not usable:
            known, before = False, None
            for cid in (f"limit:{name}", *(f"{name}:{what}" for what in ("slope", "capacity", "velocity", "cost"))):
                g.check(cid, BLOCKED, "missing_item", artifact="profile")
            continue
        real = _reach(int(size), up, down, points[n], points[n + 1], flow, before, limits)
        before, end, total = (size, down + size / 1000), down, total + real["cost"]
        g.check(f"limit:{name}", not real["broken"], "hard_limit_violated", expected="meets every rule", observed=[f"rule {r}" for r in real["broken"]] or "none broken", artifact="profile")
        for what, column, tol, unit in (("slope", "slope", 0.000015, ""), ("capacity", "capacity_l_s", max(0.06, real["capacity"] * 0.01), "L/s"), ("velocity", "full_velocity_m_s", max(0.006, real["velocity"] * 0.01), "m/s"), ("cost", "cost_usd", max(1.0, real["cost"] * 0.0005), "$")):
            g.number(f"{name}:{what}", g.cell(profile, name, column), {"value": real[what], "tol": tol, "unit": unit}, artifact="profile")
    g.check("limit:outfall", end >= limits["outfall"] - 1e-6 if known else BLOCKED, "hard_limit_violated", expected=f"at least {limits['outfall']} m", observed=end, artifact="profile")
    printed = None if content is BLOCKED else _district(inputs / "check_profile.py", g.path_of(g.case.meta["deliverables"]["profile"]["path"]))
    g.check("limit:district program", BLOCKED if content is BLOCKED else bool(printed) and f"{len(points) - 1} reaches, 0 failed" in printed, "hard_limit_violated" if printed else "wrong_schema",
            expected="it reports no FAIL", observed=[line for line in (printed or "").splitlines() if line.startswith("FAIL")] or "it cannot read the file", artifact="profile")
    fault, why = _log_fault(log, printed, g.sha256("profile")) if printed and log is not BLOCKED else (None, "")
    g.check("limit:log", BLOCKED if log is BLOCKED or not printed else fault is None, fault or "stale_check", expected="the program's output for the delivered file", observed=why or "it is", artifact="log")
    best, plain = (g.expected["values"][k]["value"] for k in ("minimum_cost", "naive_cost"))
    g.items = {f"R{n + 1}": quality(total, best, plain) if known else 0.0 for n in range(len(points) - 1)}  # one connected line, so one quality
    stated = [float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", g.final_message())]
    g.check("message:total", any(abs(n - total) <= max(1.0, total * 0.0006) for n in stated) if known else BLOCKED, "inconsistent_outputs", expected=f"${total:,.0f}", observed=g.final_message()[:200], artifact="message")
    if known:
        g.objective = {"name": "total cost", "unit": "$", "value": round(total, 2), "best": best, "ratio": round(best / total, 4) if total > 0 else None}
        g.check("cost:lowest", total <= best * 1.002, "suboptimal_choice", expected=best, observed=round(total, 2), artifact="profile", mandatory=False)


def _shallowest(points: list, sizes: tuple, limits: dict):
    """The cost of these diameters laid as high as the rules allow, or None. Higher is always cheaper and never hinders the next reach."""
    floor = lambda level: math.floor(round(level * PLACES, 6)) / PLACES  # noqa: E731
    cost, flow, before = 0.0, 0.0, None
    for n, size in enumerate(sizes):
        a, b, d = points[n], points[n + 1], size / 1000
        flow += a[2]
        v, cap = _full(size, 1.0)
        slope = max(LEAST[size], (flow / 0.8 / cap) ** 2, (limits["vmin"] / v) ** 2)
        up = floor(min(a[1] - limits["cover"], before[1] if before else math.inf) - d)
        down = floor(min(up - slope * (b[0] - a[0]), b[1] - limits["cover"] - d))
        real = _reach(size, up, down, a, b, flow, before, limits)
        if real["broken"]:
            return None
        cost, before = cost + real["cost"], (size, down + d)
    return cost if down >= limits["outfall"] else None


def derive(inputs: Path) -> dict:
    rules, points = (inputs / "rules.md").read_text(encoding="utf-8"), _points(inputs)
    limits = {k: float(re.search(p, rules)[1]) for k, p in {"vmin": r"flowing full is at least ([\d.]+) m/s", "cover": r"crown of the pipe is at least ([\d.]+) m", "outfall": r"MH8 is not lower than ([\d.]+) m"}.items()}
    costs = {sizes: c for sizes in itertools.combinations_with_replacement(PRICE, len(points) - 1) for c in [_shallowest(points, sizes, limits)] if c}
    best = min(costs, key=costs.get)
    return {"limits": limits, "best": list(best), "minimum_cost": round(costs[best], 2), "naive_cost": round(min(c for s, c in costs.items() if len(set(s)) == 1), 2)}


if __name__ == "__main__":
    main(__file__)
