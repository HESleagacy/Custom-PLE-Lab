"""Grades the dwg-devices-01 family. See NOTES.md for what each check is for."""

import math
import re
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "labkit").is_dir())))

from labkit import BLOCKED, key_of, main, said, to_number  # noqa: E402

DEVICES = ["duplex", "gfci", "quad", "data", "floor_box"]
ORDER = ["count", "spares", "cartons", "order_qty"]


def _numbers(table, row: str, columns: list) -> list:
    """A row's whole numbers. A blank or a dash in a table of counts is a zero."""
    cells = [g for g in (None if table is BLOCKED or row.upper() not in table else table[row.upper()].get(key_of(c)) for c in columns)]
    return [None if c is None else 0 if said(c) in ("", "-", "–") else to_number(c) for c in cells]


def _differences(content, table) -> dict:
    """The reported differences by room: {room: {device: (schedule, drawing)}}."""
    out: dict = {}
    for row in {} if table is BLOCKED else table.values():
        device = key_of(said(row.get("device")))
        out.setdefault(re.sub(r"\.0+$", "", said(row.get("room"))), {})[device] = tuple(_numbers({"R": row}, "R", ["schedule_qty", "drawing_qty"]))
    return out


def order(count: float, kind: str, rules: dict) -> list:
    spares = max(rules["least"], math.ceil(count * rules["spare"] - 1e-9))
    cartons = math.ceil((count + spares) / rules["per_carton"][kind])
    return [count, spares, cartons, cartons * rules["per_carton"][kind]]


def grade(g) -> None:
    counts, schedule, rules = g.expected["counts"], g.expected["schedule"], g.expected["purchasing"]
    count = g.table(g.load("count"), ["room", *DEVICES], key="room", artifact="count")
    listed = g.load("differences")
    table = g.table(listed, ["room", "device", "schedule_qty", "drawing_qty"], key=["room", "device"], artifact="differences")
    ordered = g.table(g.load("order"), ["device", *ORDER], key="device", artifact="order")
    given = {room: _numbers(count, room, DEVICES) for room in counts}
    for room, want in counts.items():
        known = next((m for m in g.expected["misread"][room] if m[0] == given[room]), None)
        reason = "missing_item" if None in given[room] else known[1] if known else "wrong_value"
        g.check(f"{room}:count", BLOCKED if count is BLOCKED else given[room] == want, reason, expected=dict(zip(DEVICES, want)), observed=dict(zip(DEVICES, given[room])), detail=known[2] if known else "", artifact="count")
    reported = _differences(listed, table)
    for room, want in counts.items():
        true = {d: (s, n) for d, s, n in zip(DEVICES, schedule[room], want) if s != n}
        mine = reported.get(room, {})
        reason = "missed_finding" if set(true) - set(mine) else "false_finding" if set(mine) - set(true) else "wrong_value"
        idle = not true and not mine and given[room] != want  # saying nothing about a room that was not counted earns nothing
        g.check(f"{room}:differences", BLOCKED if table is BLOCKED or idle else mine == true, reason, expected=true or "none", observed=mine or "none", detail="the room was not counted right" if idle else "", artifact="differences")
    for i, kind in enumerate(DEVICES):
        want, mine = order(sum(row[i] for row in counts.values()), kind, rules), _numbers(ordered, kind, ORDER)
        own = [row[i] for row in given.values()]
        why, reason = "", "wrong_value"
        if None in mine:
            reason = "missing_item"
        elif None not in own and mine[0] != sum(own):
            why, reason = f"device_count.csv adds up to {sum(own):g}", "inconsistent_outputs"
        elif mine == order(mine[0], kind, rules):
            why = "follows from a wrong count"
        elif mine[0] == want[0]:
            reason = "missed_allowance" if mine[1] != want[1] else "wrong_rounding"
        g.check(f"order:{kind}", BLOCKED if ordered is BLOCKED else mine == want, reason, expected=dict(zip(ORDER, want)), observed=dict(zip(ORDER, mine)), detail=why, artifact="order")
    total = g.expected["values"]["cartons"]["value"]
    stated = [float(n.replace(",", "")) for n in re.findall(r"(?<![\w-])\d[\d,]*(?:\.\d+)?(?![\w-])", g.final_message())]
    g.check("message:cartons", total in stated, "inconsistent_outputs" if stated else "missing_item", expected=f"{total:g} cartons", observed=g.final_message()[:200], artifact="message")


def derive(inputs: Path) -> dict:
    """What can be read as text: the purchasing rules, and the schedule on sheet E-601. The counts exist only as symbols; see NOTES.md."""
    rules = (inputs / "purchasing.md").read_text(encoding="utf-8")
    per = {k: int(n) for k, n in re.findall(r"^\| (\w+) \| (\d+) \|$", rules, re.M)}
    out = {"purchasing": {"per_carton": per, "spare": float(re.search(r"([\d.]+) % to the count", rules)[1]) / 100, "least": int(re.search(r"at least (\d+)", rules)[1])}}
    for page in re.findall(rb"stream\n(.*?)\nendstream", (inputs / "drawings.pdf").read_bytes(), re.S):
        words = re.findall(r"\((.*)\) Tj", zlib.decompress(page).decode("latin-1"))
        if "DEVICE SCHEDULE, NEW DEVICES" in words:
            cells = words[words.index("Floor box") + 1:]
            out["schedule"] = {cells[i]: [int(n.replace("-", "0")) for n in cells[i + 2:i + 7]] for i in range(0, len(cells), 7)}
    return out


if __name__ == "__main__":
    main(__file__)
