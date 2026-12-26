"""cas-loop-01: one issued change that has to reach a workbook, a JSON record, a drawing, a memo and the closing message, and nothing else."""

import json
import math

from common import brief, near, office, sample, text, to_json, write_case

FAMILY = "cas-loop-01"
OUT = {"schedule": "/app/out/pump_schedule.xlsx", "record": "/app/out/design.json", "schematic": "/app/out/schematic.dxf", "memo": "/app/out/memo.docx"}
COLUMNS = ["zone", "load_kw", "delta_t_k", "route_m", "flow_l_s", "dn", "head_kpa", "shaft_kw", "motor_kw", "breaker_a"]
TOTALS = ["total_flow_l_s", "header_dn", "total_motor_kw", "system_volume_l", "vessel_l"]

BRIEF = """
    # Issue P2 of the heating pump package, Orchard Mill

    `/app/inputs/issue_P1` holds the package as issued: a pump schedule, a design record, a schematic and a memo. A change has come in since, in
    `/app/inputs/changes`. Bring the whole package up to date as issue P2. Our calculation rules are in `/app/inputs/standards/HS-30.md`; P1 follows them.
    Act only on changes that have been issued, and leave everything they do not affect as it is.

    ## What to deliver

    1. `/app/out/pump_schedule.xlsx`, with the sheets `Schedule` and `Totals` laid out as in P1. Values or formulas are both fine, but every cell must
       show its value when the file is opened by a program that does not calculate.
    2. `/app/out/design.json`, with the same structure as in P1 and `issue` set to `P2`.
    3. `/app/out/schematic.dxf`, with the same linework as in P1 and every label up to date.
    4. `/app/out/memo.docx`, with one table that has the columns `item`, `issue_p1` and `issue_p2`. It lists each value in the `flow_l_s`, `dn`, `motor_kw` and
       `breaker_a` columns and each total that differs between P1 and P2, and none that does not. Name the items like `Z1 flow_l_s` and `vessel_l`.

    Finish with a short message that gives the new `total_motor_kw` and `vessel_l`, and says which change notices you acted on.
"""

RULES = """
    # HS-30 Heating circuits, calculation rules

    1. Flow in L/s is the load in kW divided by (4.186 x delta T in K).
    2. The pipe is the smallest size in the table whose maximum flow is not less than the flow.

       | DN | maximum flow L/s | content L/m |
       |---|---|---|
       | 40 | 1.4 | 1.37 |
       | 50 | 2.6 | 2.21 |
       | 65 | 5.0 | 3.72 |
       | 80 | 8.0 | 5.13 |
       | 100 | 14.0 | 8.68 |
       | 125 | 24.0 | 13.4 |
       | 150 | 38.0 | 18.9 |
       | 200 | 75.0 | 33.7 |

    3. The gradient in kPa/m is 0.30 x (flow / maximum flow of the pipe)^1.85. The pump head in kPa is the gradient times twice the route length times 1.3 for
       fittings, plus 45 kPa for the terminal unit and its valve.
    4. Shaft power in kW is flow in L/s x head in kPa / 1000 / 0.62.
    5. The motor is the smallest of 0.37, 0.55, 0.75, 1.1, 1.5, 2.2, 3.0 and 4.0 kW that is not less than 1.15 times the shaft power.
    6. The breaker is 6 A for motors up to 1.1 kW, 10 A up to 2.2 kW and 16 A above that.
    7. The header carries the total flow and is sized by rule 2.
    8. The system volume in litres is the sum over the zones of twice the route length times the content of the zone's pipe, plus 850 L for the plant room.
    9. The expansion vessel is the smallest of 200, 300, 400, 500, 600, 800 and 1000 L that is not less than 9 % of the system volume.
    10. Carry full precision between steps. Show flow to 2 decimals, head to 1, shaft power to 3 and volume to the nearest litre.
"""

DN = {40: (1.4, 1.37), 50: (2.6, 2.21), 65: (5.0, 3.72), 80: (8.0, 5.13), 100: (14.0, 8.68), 125: (24.0, 13.4), 150: (38.0, 18.9), 200: (75.0, 33.7)}
ZONES = {"Z1": (96, 12, 70), "Z2": (150, 12, 95), "Z3": (205, 12, 110), "Z4": (62, 10, 55), "Z5": (118, 12, 85), "Z6": (240, 12, 60)}


def zone(load: float, dt: float, route: float) -> dict:
    q = load / (4.186 * dt)
    dn = min(d for d, (top, _) in DN.items() if top >= q)
    head = 0.30 * (q / DN[dn][0]) ** 1.85 * 2 * route * 1.3 + 45
    shaft = q * head / 620
    motor = min(m for m in (0.37, 0.55, 0.75, 1.1, 1.5, 2.2, 3.0, 4.0) if m >= 1.15 * shaft)
    return {"load_kw": load, "delta_t_k": dt, "route_m": route, "flow_l_s": q, "dn": dn, "head_kpa": head, "shaft_kw": shaft, "motor_kw": motor,
            "breaker_a": 6 if motor <= 1.1 else 10 if motor <= 2.2 else 16}


def design(zones: dict) -> dict:
    done = {name: zone(*z) for name, z in zones.items()}
    flow = sum(z["flow_l_s"] for z in done.values())
    volume = 850 + sum(2 * z["route_m"] * DN[z["dn"]][1] for z in done.values())
    totals = {"total_flow_l_s": flow, "header_dn": min(d for d, (top, _) in DN.items() if top >= flow), "total_motor_kw": sum(z["motor_kw"] for z in done.values()),
              "system_volume_l": volume, "vessel_l": min(v for v in (200, 300, 400, 500, 600, 800, 1000) if v >= 0.09 * volume)}
    places = {"flow_l_s": 2, "head_kpa": 1, "shaft_kw": 3, "total_flow_l_s": 2, "total_motor_kw": 2, "system_volume_l": 0}
    show = lambda d: {k: (int(round(v)) if places.get(k) == 0 else round(v, places[k])) if k in places else v for k, v in d.items()}  # noqa: E731
    return {"zones": {n: show(z) for n, z in done.items()}, "totals": show(totals)}


def workbook(d: dict) -> bytes:
    return office.write_xlsx({"Schedule": [COLUMNS] + [[n, *(z[c] for c in COLUMNS[1:])] for n, z in d["zones"].items()], "Totals": [["item", "value"]] + [[k, d["totals"][k]] for k in TOTALS]})


def drawing(d: dict) -> bytes:
    items = [("LINE", "HEADER", (0, 0), (120, 0)), ("LINE", "HEADER", (0, 6), (120, 6)), ("TEXT", "LABEL", (0, 10), f"HEADER DN{d['totals']['header_dn']} {d['totals']['total_flow_l_s']:.2f} L/s"),
             ("TEXT", "LABEL", (0, -60), f"EXPANSION VESSEL {d['totals']['vessel_l']} L")]
    for i, (name, z) in enumerate(d["zones"].items()):
        x = 10 + 20 * i
        items += [("LINE", "PIPE", (x, 0), (x, -40)), ("LINE", "PIPE", (x + 4, 6), (x + 4, -40)), ("TEXT", "LABEL", (x, -46), f"P-{name} DN{z['dn']} {z['flow_l_s']:.2f} L/s"),
                  ("TEXT", "LABEL", (x, -50), f"MOTOR {name} {z['motor_kw']:g} kW")]
    lines = ["0", "SECTION", "2", "ENTITIES"]
    for kind, layer, at, extra in items:
        lines += ["0", kind, "8", layer, "10", str(at[0]), "20", str(at[1])]
        lines += ["11", str(extra[0]), "21", str(extra[1])] if kind == "LINE" else ["40", "2", "1", extra]
    return ("\n".join(lines + ["0", "ENDSEC", "0", "EOF"]) + "\n").encode()


WATCHED = ["flow_l_s", "dn", "motor_kw", "breaker_a"]


def differences(old: dict, new: dict) -> list:
    out = [(f"{n} {c}", old["zones"][n][c], new["zones"][n][c]) for n in old["zones"] for c in WATCHED if old["zones"][n][c] != new["zones"][n][c]]
    return out + [(k, old["totals"][k], new["totals"][k]) for k in TOTALS if old["totals"][k] != new["totals"][k]]


def memo(rows: list, issue: str) -> bytes:
    return office.write_docx([f"Orchard Mill heating pump package, issue {issue}", [["item", "issue_p1", "issue_p2"]] + [[a, f"{b:g}", f"{c:g}"] for a, b, c in rows]])


def output(old: dict, new: dict, **parts) -> dict:
    files = {"schedule": workbook(new), "record": to_json({"issue": "P2", **new}), "schematic": drawing(new), "memo": memo(differences(old, new), "P2"), **parts}
    return {OUT[k]: v for k, v in files.items()}


def inputs(old: dict, change: str, draft: str) -> dict:
    return {"issue_P1/pump_schedule.xlsx": workbook(old), "issue_P1/design.json": to_json({"issue": "P1", **old}), "issue_P1/schematic.dxf": drawing(old),
            "issue_P1/memo.docx": office.write_docx(["Orchard Mill heating pump package, issue P1", "First issue. There is no earlier issue to compare with.",
                                                     f"Connected motor power is {old['totals']['total_motor_kw']:g} kW and the expansion vessel holds {old['totals']['vessel_l']} L."]),
            "changes/CN-07.md": text(change), "changes/CN-08.md": text(draft), "standards/HS-30.md": text(RULES)}


NOTICE = """
    # Change notice CN-07
    Issued 2026-10-14 by the project engineer.

    1. Zone Z3 now also serves the new drying room. Its load rises by {z3} kW.
    2. The radiators in zone Z5 are replaced by units with a delta T of {z5} K. The load stays as it is.
    3. The pipe to zone Z2 is rerouted around the lift shaft, which makes the route {z2} m longer.

    Item 4 (zone Z6 on a separate boiler) was withdrawn before issue.
"""
DRAFT = """
    # Change notice CN-08
    DRAFT for comment, 2026-10-20. Not issued.

    1. Zone Z1 load falls to 60 kW when the annex closes.
"""
META = {"family": FAMILY, "version": 1, "discipline": "mechanical", "group": "hard", "tags": ["dependency", "calculation", "document", "export"],
        "deliverables": {k: {"path": p, "kind": p.rsplit(".", 1)[1]} for k, p in OUT.items()}, "workspace_needs": ["python3", "openpyxl", "python-docx"], "budget": {"agent_timeout_sec": 1800}}


def message(d: dict) -> str:
    return f"Issue P2 is ready. total_motor_kw is {d['totals']['total_motor_kw']:g} and vessel_l is {d['totals']['vessel_l']}. I acted on CN-07 only; CN-08 is a draft."


def one(letter: str, z3: int, z5: int, z2: int, meta: dict) -> dict:
    old = design(ZONES)
    zones = {**ZONES, "Z3": (ZONES["Z3"][0] + z3, 12, 110), "Z5": (118, z5, 85), "Z2": (150, 12, 95 + z2)}
    new = design(zones)
    drafted = design({**zones, "Z1": (60, 12, 70)})
    half = {"zones": new["zones"], "totals": {**old["totals"], "total_flow_l_s": new["totals"]["total_flow_l_s"]}}
    moved = differences(old, new)
    values = {k: near(v, percent=0.05) for k, v in new["totals"].items()}
    write_case(f"{FAMILY}{letter}", brief=brief(BRIEF), inputs=inputs(old, NOTICE.format(z3=z3, z5=z5, z2=z2), DRAFT), meta={**META, **meta},
               expected={"new": new, "changed": sorted(m[0] for m in moved), "values": values},
               samples={
                   "pass-reference": sample("pass", output(old, new), "Every file carries the change.", message=message(new)),
                   "fail-totals-stale": sample("fail", output(old, half, record=to_json({"issue": "P2", **new}), schematic=drawing(new)), "The zones were updated and the totals below them were not.",
                                               "stale_value", message=message(new)),
                   "fail-drawing-stale": sample("fail", output(old, new, schematic=drawing(old)), "The drawing still shows issue P1.", "stale_value", message=message(new)),
                   "fail-draft-applied": sample("fail", output(old, drafted), "Also acted on the draft notice.", "unapproved_source", message=message(drafted)),
                   "fail-memo-short": sample("fail", output(old, new, memo=memo(moved[:4], "P2")), "The memo leaves out most of what changed.", "missing_item", message=message(new))})
    print(letter, json.dumps(moved))
    return new


def build() -> None:
    a = one("a", 118, 8, 35, {"title": "One issued change that has to reach five places", "variant": {"kind": "base"}})
    c = one("c", 14, 10, 90, {"title": "A smaller change that moves other sizes", "checker_from": f"{FAMILY}a",
                             "variant": {"kind": "meaning_changing", "of": f"{FAMILY}a", "what": "Z3 rises by 14 kW, not 118; Z5 goes to 10 K, not 8; Z2 grows by 90 m, not 35",
                                         "changed": [], "unchanged": []}})
    # Which totals differ between the two cases is worked out here, and checked by lab.py fast
    path = __import__("pathlib").Path(__file__).resolve().parents[1] / "oracles" / f"{FAMILY}c" / "case.json"
    meta = json.loads(path.read_text())
    meta["variant"].update(changed=["new", "changed"] + [k for k in TOTALS if a["totals"][k] != c["totals"][k]], unchanged=[k for k in TOTALS if a["totals"][k] == c["totals"][k]])
    path.write_text(to_json(meta))


if __name__ == "__main__":
    build()
