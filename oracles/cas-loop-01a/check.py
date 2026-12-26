"""Grades the cas-loop-01 family. See NOTES.md for what each check is for."""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "labkit").is_dir())))

from labkit import BLOCKED, key_of, main, office, plain, said, to_number  # noqa: E402

COLUMNS = ["zone", "load_kw", "delta_t_k", "route_m", "flow_l_s", "dn", "head_kpa", "shaft_kw", "motor_kw", "breaker_a"]
TOTALS = ["total_flow_l_s", "header_dn", "total_motor_kw", "system_volume_l", "vessel_l"]
TOL = {"flow_l_s": 0.0051, "head_kpa": 0.051, "shaft_kw": 0.00051, "total_flow_l_s": 0.0051, "system_volume_l": 0.51, "motor_kw": 0.001, "total_motor_kw": 0.001}


def _issued(inputs: Path) -> dict:
    return json.loads((inputs / "issue_P1/design.json").read_text(encoding="utf-8"))


def _entities(d: dict) -> dict:
    """What each label on the drawing should say, as name -> numbers."""
    out = {f"P-{n}": (z["dn"], z["flow_l_s"]) for n, z in d["zones"].items()}
    out.update({f"MOTOR {n}": (z["motor_kw"],) for n, z in d["zones"].items()})
    return {**out, "HEADER": (d["totals"]["header_dn"], d["totals"]["total_flow_l_s"]), "EXPANSION VESSEL": (d["totals"]["vessel_l"],)}


def grade(g) -> None:
    new, old = g.expected["new"], _issued(g.case.fixture / "inputs")

    def why(wrong: list, was) -> str:
        """`wrong` holds (zone or total, column, value found)."""
        if any(v is None for _, _, v in wrong):
            return "missing_item"
        if any(n == "Z1" for n, _, _ in wrong):
            return "unapproved_source"
        return "stale_value" if any(v is not None and abs(v - was(n, c)) <= TOL.get(c, 1e-6) for n, c, v in wrong) else "wrong_value"

    def compare(label: str, read, artifact: str, blocked: bool) -> None:
        """One check for each changed zone and total, and one for all that stays. Leaving the rest alone counts only if something was brought up to date."""
        zones, totals, untouched = [], [], []
        for name, want in new["zones"].items():
            wrong = [(name, c, v) for c in COLUMNS[1:] for v in [read("zones", name, c)] if v is None or abs(v - want[c]) > TOL.get(c, 1e-6)]
            if want == old["zones"][name]:
                untouched += wrong
            else:
                zones.append((name, not wrong, why(wrong, lambda n, c: old["zones"][n][c]), str({c: want[c] for _, c, _ in wrong}), str({c: v for _, c, v in wrong})))
        for name in TOTALS:
            v, want = read("totals", name, None), new["totals"][name]
            ok = v is not None and abs(v - want) <= TOL.get(name, 1e-6)
            if want == old["totals"][name]:
                untouched += [] if ok else [(name, "value", v)]
            else:
                totals.append((name, ok, "missing_item" if v is None else "stale_value" if v == old["totals"][name] else "wrong_value", want, v))
        updated = any(ok for _, ok, *_ in zones + totals)
        reason = "missing_item" if any(v is None for *_, v in untouched) else "unapproved_source" if any(n == "Z1" for n, *_ in untouched) else "unexpected_change"
        for name, ok, reason, want, found in [*zones, ("unaffected values", not untouched if updated else BLOCKED, reason, "as in issue P1", str(untouched[:4]) if updated else "nothing was brought up to date"), *totals]:
            g.check(f"{label}:{name}", BLOCKED if blocked else ok, reason, expected=want, observed=found, artifact=artifact)

    book = g.load("schedule")
    sheet = g.table(book, COLUMNS, key="zone", artifact="schedule", sheet="Schedule")
    totals = g.table(book, ["item", "value"], key="item", artifact="schedule", sheet="Totals")
    uncached = [] if book is BLOCKED else [f"{s}: ={c.formula}" for s, r in book.items() for row in r for c in row if not c.cached]
    g.check("workbook:shows values", BLOCKED if book is BLOCKED else not uncached, "uncomputed_formula", expected="a stored value in every cell", observed=uncached[:3], artifact="schedule")
    compare("workbook", lambda part, name, c: to_number(plain(g.cell(sheet, name, c) if part == "zones" else g.cell(totals, name, "value"))), "schedule", sheet is BLOCKED or totals is BLOCKED)

    record = g.load("record")

    def field(part: str, name: str, c):
        node = record.get(part) if isinstance(record, dict) else None
        node = node.get(name) if isinstance(node, dict) else None
        return to_number(node if c is None else node.get(c) if isinstance(node, dict) else None)
    compare("record", field, "record", record is BLOCKED)
    g.choice("record:issue", g.field(record, "issue"), "P2", wrong={"P1": "stale_value"}, artifact="record")

    drawing = g.load("schematic")
    if drawing is BLOCKED:
        labels, lines = {}, []
    else:
        labels = {}
        for e in drawing:
            m = re.match(r"\s*(P-Z\d|MOTOR Z\d|HEADER|EXPANSION VESSEL)\b(.*)", e.text, re.S)
            if m:
                labels.setdefault(m[1], []).append(tuple(float(n) for n in re.findall(r"\d+(?:\.\d+)?", m[2])))
        lines = sorted((e.layer, *sorted(e.points)) for e in drawing if e.kind == "LINE")
    before, strays, updated = _entities(old), [], 0
    for name, want in _entities(new).items():
        found = labels.get(name, [])
        ok = len(found) == 1 and len(found[0]) == len(want) and all(abs(a - b) <= 0.0051 for a, b in zip(found[0], want))
        reason = "missing_item" if not found else "wrong_schema" if len(found) > 1 else "stale_value" if found[0] == tuple(map(float, before[name])) else "unapproved_source" if "Z1" in name else "wrong_value"
        if want == before[name]:
            strays += [] if ok else [(name, reason)]
        else:
            updated += g.check(f"drawing:{name}", BLOCKED if drawing is BLOCKED else ok, reason, expected=want, observed=found, artifact="schematic")
    g.check("drawing:unaffected labels", BLOCKED if drawing is BLOCKED or not updated else not strays, strays[0][1] if strays else "unexpected_change",
            expected="as in issue P1", observed=str([n for n, _ in strays[:4]]) if updated else "nothing was brought up to date", artifact="schematic")
    source = sorted((e.layer, *sorted(e.points)) for e in office.read_dxf((g.case.fixture / "inputs/issue_P1/schematic.dxf").read_bytes()) if e.kind == "LINE")
    g.check("drawing:linework", BLOCKED if drawing is BLOCKED else lines == source, "unexpected_change", expected=f"{len(source)} lines as in P1", observed=len(lines), artifact="schematic")

    memo = g.load("memo")
    rows, number = {}, lambda t: to_number(re.sub(r"(?i)^DN\s*", "", said(t)))
    for table in [] if memo is BLOCKED else memo.tables:
        if table and [key_of(c) for c in table[0][:3]] == ["item", "issue_p1", "issue_p2"]:
            rows = {key_of(said(r[0])): (number(r[1]), number(r[2])) for r in table[1:] if len(r) > 2}

    def pair(name: str) -> tuple:
        zone, _, column = name.rpartition(" ")
        return tuple(d["zones"][zone][column] if zone else d["totals"][column] for d in (old, new))
    listed = {key_of(name): pair(name) for name in g.expected["changed"]}
    absent, extra = sorted(set(listed) - set(rows)), sorted(set(rows) - set(listed))
    wrong = [n for n in listed if n in rows and any(a is None or abs(a - b) > 0.0051 for a, b in zip(rows[n], listed[n]))]
    g.check("memo:complete", BLOCKED if memo is BLOCKED else not absent, "missing_item", expected=f"{len(listed)} rows", observed=f"missing {absent[:6]}", artifact="memo")
    g.check("memo:nothing extra", BLOCKED if memo is BLOCKED else bool(rows) and not extra, "false_finding", expected="only what changed", observed=extra[:6], artifact="memo")
    g.check("memo:values", BLOCKED if memo is BLOCKED else bool(rows) and not wrong, "wrong_value", expected="the values of both issues", observed=wrong[:6], artifact="memo")

    words = g.final_message()
    numbers = [float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", words)]
    for name in ("total_motor_kw", "vessel_l"):
        g.check(f"message:{name}", new["totals"][name] in numbers, "inconsistent_outputs", expected=new["totals"][name], observed=words[:200], artifact="message")


def derive(inputs: Path) -> dict:
    """Applies the issued notice to P1 with the rules as written in the standard."""
    rules = (inputs / "standards/HS-30.md").read_text(encoding="utf-8")
    pipes = [(int(a), float(b), float(c)) for a, b, c in re.findall(r"\| (\d+) \| ([\d.]+) \| ([\d.]+) \|", rules)]
    flat = " ".join(rules.split())
    motors, vessels = ([float(n) for n in re.findall(r"\d+(?:\.\d+)?", re.search(p, flat)[1])] for p in (r"smallest of ([\d., and]+) kW", r"vessel is the smallest of ([\d, and]+) L"))
    notice = " ".join((inputs / "changes/CN-07.md").read_text(encoding="utf-8").split())
    old = _issued(inputs)
    zones = {n: dict(z) for n, z in old["zones"].items()}
    zones["Z3"]["load_kw"] += int(re.search(r"rises by (\d+) kW", notice)[1])
    zones["Z5"]["delta_t_k"] = int(re.search(r"delta T of (\d+) K", notice)[1])
    zones["Z2"]["route_m"] += int(re.search(r"route (\d+) m longer", notice)[1])
    size = lambda q: next(p for p in pipes if p[1] >= q)  # noqa: E731
    flow, motor_sum, volume, number = 0.0, 0.0, 850.0, lambda v: int(v) if float(v).is_integer() else v
    for z in zones.values():
        q = z["load_kw"] / 4.186 / z["delta_t_k"]
        dn, top, content = size(q)
        head = 45 + 2.6 * z["route_m"] * 0.3 * (q / top) ** 1.85
        shaft = q * head / 1000 / 0.62
        motor = next(m for m in motors if m >= 1.15 * shaft)
        flow, motor_sum, volume = flow + q, motor_sum + motor, volume + 2 * z["route_m"] * content
        z.update(flow_l_s=round(q, 2), dn=dn, head_kpa=round(head, 1), shaft_kw=round(shaft, 3), motor_kw=number(motor), breaker_a=6 if motor <= 1.1 else 10 if motor <= 2.2 else 16)
    totals = {"total_flow_l_s": round(flow, 2), "header_dn": size(flow)[0], "total_motor_kw": round(motor_sum, 2), "system_volume_l": round(volume), "vessel_l": int(next(v for v in vessels if v >= 0.09 * volume))}
    changed = [f"{n} {c}" for n in zones for c in ("flow_l_s", "dn", "motor_kw", "breaker_a") if zones[n][c] != old["zones"][n][c]] + [k for k in TOTALS if totals[k] != old["totals"][k]]
    return {"new": {"zones": zones, "totals": totals}, "changed": sorted(changed), **totals}


if __name__ == "__main__":
    main(__file__)
