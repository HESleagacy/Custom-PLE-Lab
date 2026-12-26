"""Grades the ele-feeder-01 family (a to c). See NOTES.md for what each check is for."""

import csv
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "labkit").is_dir())))

from labkit import BLOCKED, main, said, to_number  # noqa: E402

VOLTS = 400.0
SCHEDULE = ["feeder", "conductor_mm2", "sets", "design_length_m", "derated_ampacity_a", "voltage_drop_pct", "cost_usd", "governing_limit"]
REGISTER = ["requirement", "document", "revision", "clause", "value", "unit"]
# Where the standard states each limit: its clause, the words around the number, and its unit
LIMITS = {
    "running_current_factor": ("4.1", r"of ([\d.]+) times", ""),
    "voltage_drop_limit": ("4.3", r"exceed ([\d.]+) %", "%"),
    "length_allowance_per_end": ("4.4", r"plus (\d+) m at each end", "m"),
    "parallel_minimum_size": ("4.5", r"smaller than (\d+) mm2 when", "mm2"),
    "parallel_maximum_sets": ("4.5", r"no more than (\d+) sets", ""),
    "life_safety_minimum_size": ("4.6", r"smaller than (\d+) mm2", "mm2"),
}


def _load(inputs: Path) -> tuple:
    with open(inputs / "cable_data.csv", encoding="utf-8", newline="") as f:
        cables = {}
        for r in csv.DictReader(f):  # ohm per km and milliohm per metre are the same number
            res, rea = (float(next(v for k, v in r.items() if k.startswith(p))) for p in ("r_", "x_"))
            cables[int(r["conductor_mm2"])] = {"amps": float(r["ampacity_a"]), "r": res, "x": rea, "price": float(r["price_usd_per_m"])}
    with open(inputs / "load_list.csv", encoding="utf-8", newline="") as f:
        loads = {}
        for r in csv.DictReader(f):
            route = float(r["route_length_m"]) if "route_length_m" in r else float(r["route_length_km"]) * 1000
            loads[r["feeder"]] = {"amps": float(r["running_current_a"]), "pf": float(r["power_factor"]), "route": route,
                                  "factor": float(r["ambient_factor"]) * float(r["grouping_factor"]), "life": r["life_safety"] == "yes"}
    return cables, loads


def _design(load: dict, cable: dict, size: int, sets: int, rule: dict) -> dict:
    """Returns the calculated values for one selection and the limits it breaks."""
    length = load["route"] + 2 * rule["length_allowance_per_end"]
    amps = cable["amps"] * load["factor"] * sets
    ohms = cable["r"] * load["pf"] + cable["x"] * math.sqrt(1 - load["pf"] ** 2)
    drop = 100 * math.sqrt(3) * load["amps"] / sets * length / 1000 * ohms / VOLTS
    broken = {
        "ampacity": amps < rule["running_current_factor"] * load["amps"],
        "voltage_drop": drop > rule["voltage_drop_limit"],
        "minimum_size": (sets > 1 and size < rule["parallel_minimum_size"]) or (load["life"] and size < rule["life_safety_minimum_size"]),
        "maximum_sets": sets > rule["parallel_maximum_sets"],
    }
    return {"length": length, "amps": amps, "drop": drop, "cost": sets * (cable["price"] * length + 360), "broken": [k for k, v in broken.items() if v]}


def grade(g) -> None:
    want = g.expected["requirements"]
    rule = {k: v["value"] for k, v in want.items()}
    cables, loads = _load(g.case.fixture / "inputs")
    schedule = g.table(g.load("schedule"), SCHEDULE, key="feeder", artifact="schedule")
    register = g.table(g.load("register"), REGISTER, key="requirement", artifact="register")

    # The limits applied, and where they come from
    for name, spec in want.items():
        found, clause = to_number(g.cell(register, name, "value")), g.cell(register, name, "clause")
        edition = (re.findall(r"\b[A-Z]\b", re.sub(r"\bREV(ISION)?\b", "", said(g.cell(register, name, "revision")).upper())) or [""])[0]
        cited = re.search(r"\d+\.\d+", said(clause))
        old = edition == "A" or (found == spec["old"] != spec["value"])
        unit = re.sub(r"^met(re|er)s?\b", "m", said(g.cell(register, name, "unit")).lower().replace("percent", "%").replace("\u00b2", "2"))
        units_ok = not spec["unit"] or bool(re.match(re.escape(spec["unit"]) + r"(?![a-z0-9])", unit))
        ok = found == spec["value"] and edition == g.expected["revision"] and bool(cited) and cited[0] == spec["clause"] and units_ok \
            and "210" in said(g.cell(register, name, "document"))
        reason = ("missing_item" if clause is None else "wrong_revision" if old else "wrong_value" if found != spec["value"]
                  else "wrong_units" if not units_ok else "wrong_citation")
        g.check(f"requirement:{name}", BLOCKED if register is BLOCKED else ok, reason, expected=f"{spec['value']} (ES-210 Rev B, {spec['clause']})",
                observed=f"{found} (Rev {edition}, {said(clause)})", artifact="register")

    total, compliant = 0.0, True
    for name, load in loads.items():
        size, sets = (to_number(g.cell(schedule, name, c)) for c in ("conductor_mm2", "sets"))
        chosen = size in cables and sets is not None and sets >= 1 and sets == int(sets)
        g.check(f"{name}:selection", BLOCKED if schedule is BLOCKED else chosen, "missing_item" if size is None or sets is None else "wrong_schema",
                expected="a size from the cable table and a whole number of sets", observed=[size, sets], artifact="schedule")
        if not chosen:  # nothing to recompute, so the rest of this feeder is unknown
            compliant = False
            for what in ("limits", "design_length", "ampacity", "voltage_drop", "cost", "governing_limit"):
                g.check(f"{name}:{what}", BLOCKED, "missing_item", artifact="schedule")
            continue
        size, sets = int(size), int(sets)
        real = _design(load, cables[size], size, sets, rule)
        compliant &= not real["broken"]
        total += real["cost"]
        g.check(f"{name}:limits", not real["broken"], "hard_limit_violated", expected="meets every clause", observed=real["broken"] or "none broken",
                detail=f"{sets} x {size} mm2 carries {real['amps']:.1f} A and drops {real['drop']:.2f} %", artifact="schedule")

        # The reported figures must be true of the cable that was chosen, whichever it is
        short, ends = load["route"], "termination allowance left out"
        bare = cables[size]
        g.number(f"{name}:design_length", g.cell(schedule, name, "design_length_m"),
                 {"value": real["length"], "tol": 0.05, "unit": "m", "traps": [{"value": short, "reason": "missed_allowance", "why": ends}]}, artifact="schedule")
        g.number(f"{name}:ampacity", g.cell(schedule, name, "derated_ampacity_a"),
                 {"value": real["amps"], "tol": real["amps"] * 0.005, "unit": "A", "traps": [
                     {"value": bare["amps"] * sets, "reason": "wrong_equation", "why": "not derated"},
                     *([{"value": real["amps"] / sets, "reason": "wrong_equation", "why": "for one set, not all"}] if sets > 1 else [])]}, artifact="schedule")
        said_drop = to_number(g.cell(schedule, name, "voltage_drop_pct"))
        claims = "voltage_drop" in real["broken"] and said_drop is not None and said_drop <= rule["voltage_drop_limit"]
        g.number(f"{name}:voltage_drop", g.cell(schedule, name, "voltage_drop_pct"),
                 {"value": real["drop"], "tol": 0.051, "unit": "%", "traps":
                  [{"value": said_drop, "reason": "false_verification", "why": "reported as within the limit when it is not"}] if claims else [
                      {"value": real["drop"] * short / real["length"], "reason": "missed_allowance", "why": ends},
                      {"value": real["drop"] * rule["running_current_factor"], "reason": "wrong_equation", "why": "design current used instead of running current"}]},
                 artifact="schedule")
        g.number(f"{name}:cost", g.cell(schedule, name, "cost_usd"),
                 {"value": real["cost"], "tol": 1.0, "unit": "$", "traps": [
                     {"value": sets * (bare["price"] * short + 360), "reason": "missed_allowance", "why": ends},
                     {"value": sets * bare["price"] * real["length"], "reason": "missed_allowance", "why": "termination cost left out"}]}, artifact="schedule")
        smaller = max((s for s in cables if s < size), default=None)
        limits = _design(load, cables[smaller], smaller, sets, rule)["broken"] if smaller else ["minimum_size"]
        stated = said(g.cell(schedule, name, "governing_limit")).lower()
        named = [w.strip().replace(" ", "_").replace("-", "_") for w in re.split(r"[,;/+&]|\band\b", stated)]
        g.check(f"{name}:governing_limit", all(n in (limits or ["none"]) for n in named), "missing_basis", expected=limits or ["none"], observed=stated,
                detail=f"what rules out {sets} x {smaller} mm2", artifact="schedule")

    if compliant and schedule is not BLOCKED:
        best = g.expected["values"]["minimum_cost"]["value"]
        g.objective = {"name": "installed cost", "unit": "$", "value": round(total, 2), "best": best, "ratio": round(min(1.0, best / total), 4)}
        g.check("cost:lowest", total <= best + 1, "suboptimal_choice", expected=best, observed=total, artifact="schedule", mandatory=False)


def _limits(standard: str) -> dict:
    """Reads each limit from the clause that states it; 0 if that clause does not."""
    clauses = {p[:3]: " ".join(p.split()) for p in re.split(r"\n(?=\d\.\d )", standard)}
    found = {k: re.search(pattern, clauses[c]) for k, (c, pattern, _) in LIMITS.items()}
    return {k: float(m[1]) if m else 0 for k, m in found.items()}


def derive(inputs: Path) -> dict:
    """Reads the limits from the standard in force and tries every size and number of sets."""
    editions = [p.read_text(encoding="utf-8") for p in (inputs / "standards").iterdir()]
    current, old = sorted(editions, key=lambda t: "In force" not in t)
    rule, before = _limits(current), _limits(old)
    cables, loads = _load(inputs)
    out = {"revision": re.search(r"Revision (\w)", current)[1], "best": {}, "minimum_cost": 0.0,
           "requirements": {k: {"value": v, "clause": LIMITS[k][0], "unit": LIMITS[k][2], "old": before[k]} for k, v in rule.items()}}
    for name, load in loads.items():
        options = [(d["cost"], size, sets, d["drop"]) for size, cable in cables.items() for sets in range(1, 7)
                   for d in [_design(load, cable, size, sets, rule)] if not d["broken"]]
        cost, size, sets, drop = min(options)
        out["best"][name] = [size, sets]
        out[f"{name}/cost_usd"], out[f"{name}/voltage_drop_pct"] = cost, round(drop, 4)
        out["minimum_cost"] += cost
    return out


if __name__ == "__main__":
    main(__file__)
