"""dwg-devices-01: count devices on a set of electrical drawings, compare them with an old schedule, and order them."""

import math
import random

import pdf
from common import brief, sample, text, to_csv, value, write_case

FAMILY = "dwg-devices-01"
COUNT, DIFFERENCES, ORDER = "/app/out/device_count.csv", "/app/out/differences.csv", "/app/out/order.csv"
DEVICES = ["duplex", "gfci", "quad", "data", "floor_box"]
PER_CARTON, SPARE, LEAST = {"duplex": 10, "gfci": 4, "quad": 6, "data": 12, "floor_box": 2}, 0.05, 2

BRIEF = """
    # Device take-off, Fernhill Library, level 1

    `/app/inputs/drawings.pdf` holds the electrical drawings of level 1. Count the devices that have to be supplied, room by room, compare your count with the device
    schedule on sheet E-601, and work out what to order. The notes on sheet E-001 say what counts. The purchasing rules are in `/app/inputs/purchasing.md`.

    ## What to deliver

    1. `/app/out/device_count.csv` with the columns `room,duplex,gfci,quad,data,floor_box` and one row for every room from 100 to 114. Write 0 where nothing is to be supplied.

    2. `/app/out/differences.csv` with the columns `room,device,schedule_qty,drawing_qty` and one row for every quantity in the schedule that differs from your count. Use the device
       names of the first file. Leave out quantities that agree.

    3. `/app/out/order.csv` with the columns `device,count,spares,cartons,order_qty` and one row per device.

    Finish with a short message that gives the total number of cartons.
"""
PURCHASING = """
    # Purchasing rules for wiring devices

    1. Add spares of 5 % to the count of each device, rounded up to a whole number, and at least 2.
    2. Order full cartons only. `order_qty` is the number of devices in the cartons ordered.

    | Device | Per carton |
    |---|---|
    | duplex | 10 |
    | gfci | 4 |
    | quad | 6 |
    | data | 12 |
    | floor_box | 2 |
"""
# The whole floor on one grid, in points: x and y of the low corner, then of the high corner.
ROOMS = {"100": ("CORRIDOR", 0, 280, 1600, 360), "101": ("ENTRANCE HALL", 0, 360, 230, 640), "102": ("ISSUE DESK", 230, 360, 500, 640), "103": ("READING ROOM", 500, 360, 780, 640),
         "104": ("OFFICE", 0, 0, 200, 280), "105": ("PLANT ROOM", 200, 0, 400, 280), "106": ("KITCHENETTE", 400, 0, 580, 280), "107": ("CHILDREN'S LIBRARY", 580, 0, 1120, 280),
         "108": ("WORKSHOP", 780, 360, 1080, 640), "109": ("STUDY 1", 1080, 360, 1210, 640), "110": ("STUDY 2", 1210, 360, 1340, 640), "111": ("STUDY 3", 1340, 360, 1470, 640),
         "112": ("STUDY 4", 1470, 360, 1600, 640), "113": ("CAFE", 1120, 0, 1360, 280), "114": ("STORE", 1360, 0, 1600, 280)}
MATCH, STRIP = 780, 120  # where the two plans meet, and how far each one runs on beyond it
VIEWS = {"E-101": (0, MATCH + STRIP), "E-102": (MATCH - STRIP, 1600)}
TAGS = {"100": [(330, 320), (1180, 320)], "107": [(680, 150), (960, 150)]}
STUDIES = ("109", "110", "111", "112")
AT = (50, 110)  # where a plan sits on its sheet


# ---------------------------------------------------------------- symbols

def symbol(sheet, kind: str, x: float, y: float, inward: tuple, state: str = "new", k: float = 1.0) -> None:
    """Draws one device. New devices are solid, existing ones dashed, and deleted ones crossed out. `inward` points from the wall into the room."""
    dash = f"{2 * k:.1f} {1.6 * k:.1f}" if state == "existing" else ""
    r, reach, off, upright = 5.5 * k, 9 * k, 1.9 * k, inward[0] == 0

    def pair(vertical: bool) -> None:
        for s in (-off, off):
            sheet.line((x + s, y - reach), (x + s, y + reach), dash=dash) if vertical else sheet.line((x - reach, y + s), (x + reach, y + s), dash=dash)

    if kind in ("duplex", "gfci", "quad"):
        sheet.circle(x, y, r, dash=dash)
        pair(upright)
        if kind == "quad":
            pair(not upright)
        if kind == "gfci":
            sheet.text(x + 17 * k * inward[0], y + 15 * k * inward[1] - 2.3 * k, "GFI", 6.5 * k, middle=True)
    elif kind == "data":
        points = (x - 6 * k, y - 4.5 * k), (x + 6 * k, y - 4.5 * k), (x, y + 6 * k)
        sheet.line(*points, dash=dash, close=True, fill=state != "existing")
    else:
        sheet.box(x - r, y - r, 2 * r, 2 * r, dash=dash)
        sheet.line((x - r, y - r), (x + r, y + r), dash=dash)
        sheet.line((x - r, y + r), (x + r, y - r), dash=dash)
    if state == "deleted":
        for s in (1, -1):
            sheet.line((x - 11 * k, y - 11 * k * s), (x + 11 * k, y + 11 * k * s), width=1.5)


# ---------------------------------------------------------------- the floor

def door(room: str) -> tuple:
    """The middle of a room's door, which opens on the corridor."""
    _, x0, y0, x1, y1 = ROOMS[room]
    return (x0 + 34, y0) if y0 >= 360 else (x0 + 34, y1)


def places(room: str) -> tuple:
    """Where devices can go in a room: (along the walls, on the floor)."""
    _, x0, y0, x1, y1 = ROOMS[room]
    doors = [door(r) for r in ROOMS if r != "100"] if room == "100" else [door(room)]
    edges = [MATCH - STRIP, MATCH + STRIP] + [MATCH] * (room in TAGS)  # no symbol is cut by the edge of a sheet, or stands on the match line
    clear = lambda x, y: all(math.dist((x, y), d) > 36 for d in doors) and all(abs(x - e) > 18 for e in edges)  # noqa: E731
    walls = [(x, y, way) for y, way in ((y0 + 13, (0, 1)), (y1 - 13, (0, -1))) for x in range(int(x0) + 34, int(x1) - 30, 30) if clear(x, y)]
    if room != "100":
        walls += [(x, y, way) for x, way in ((x0 + 13, (1, 0)), (x1 - 13, (-1, 0))) for y in range(int(y0) + 46, int(y1) - 40, 30) if clear(x, y)]
    tags = TAGS.get(room, [((x0 + x1) / 2, (y0 + y1) / 2)])
    floor = [(x, y, (0, 1)) for x in range(int(x0) + 60, int(x1) - 50, 48) for y in range(int(y0) + 62, int(y1) - 50, 42) if clear(x, y) and all(abs(x - a) > 55 or abs(y - b) > 24 for a, b in tags)]
    return walls, floor


def furnish(rng, room: str, new: dict, existing: dict) -> list:
    """Places a room's devices. Returns (kind, x, y, way into the room, state) for each."""
    walls, floor = places(room)
    rng.shuffle(walls)
    rng.shuffle(floor)
    return [(kind, *(floor if kind == "floor_box" else walls).pop(), state) for state, wanted in (("new", new), ("existing", existing)) for kind, n in wanted.items() for _ in range(n)]


def revise(rng, room: str, drawn: list, deleted: dict, added: dict) -> list:
    """The same room after a sketch that deletes some devices and adds others."""
    walls, floor = places(room)
    taken = {(d[1], d[2]) for d in drawn}
    free = {False: [p for p in walls if p[:2] not in taken], True: [p for p in floor if p[:2] not in taken]}
    out, left = [], dict(deleted)
    for d in drawn:
        go = d[4] == "new" and left.get(d[0], 0) > 0
        left[d[0]] = left.get(d[0], 0) - go
        out.append((*d[:4], "deleted" if go else d[4]))
    for spots in free.values():
        rng.shuffle(spots)
    return out + [(kind, *free[kind == "floor_box"].pop(), "new") for kind, n in added.items() for _ in range(n)]


def tally(drawn: list, states=("new",)) -> list:
    return [sum(d[0] == kind and d[4] in states for d in drawn) for kind in DEVICES]


# ---------------------------------------------------------------- sheets

def frame(number: str, title: str, revision: str, date: str, notes: list = ()):
    sheet = pdf.Sheet()
    sheet.box(16, 16, 1158, 810, 1.6)
    sheet.line((1010, 16), (1010, 826), width=1.2)
    for y in (90, 150, 200, 250):
        sheet.line((1010, y), (1174, y), width=0.8)
    sheet.text(1020, 232, "FERNHILL LIBRARY", 11, True)
    sheet.text(1020, 215, "Level 1, power and data", 8.5)
    for n, line in enumerate(title.split("|")):
        sheet.text(1020, 184 - 13 * n, line, 10, True)
    sheet.text(1020, 132, f"Revision {revision}", 9)
    sheet.text(1020, 104, date, 9)
    sheet.text(1020, 42, number, 30, True)
    for n, line in enumerate(notes):
        sheet.text(1020, 800 - 13 * n, line, 8)
    return sheet


def tables(sheet, room: str, drawn: list, ox: float, oy: float, view: tuple) -> None:
    """Grey tables and chairs on the free floor. They are furniture, not devices."""
    used = {(d[1], d[2]) for d in drawn}
    for x, y, _ in [p for p in places(room)[1] if p[:2] not in used][::3]:
        if view[0] + 30 < x < view[1] - 30:
            sheet.box(ox + x - 15, oy + y - 7, 30, 14, 0.5, grey=0.65)
            for cx in (-9, 9):
                for cy in (-12, 12):
                    sheet.circle(ox + x + cx, oy + y + cy, 3.6, 0.5, grey=0.65)


def plan(number: str, floor: dict, notes: dict):
    low, high = VIEWS[number]
    west = number == "E-101"
    sheet = frame(number, "PLAN, WEST PART" if west else "PLAN, EAST PART", "2", "30 October 2026", ["See E-001 for the legend", "and the notes."])
    ox, oy = AT[0] - low, AT[1]
    for room, (name, x0, y0, x1, y1) in ROOMS.items():
        a, b = max(x0, low), min(x1, high)
        if a >= b:
            continue
        for y in (y0, y1):
            sheet.line((ox + a, oy + y), (ox + b, oy + y), width=2.2)
        for x in (x0, x1):
            if low <= x <= high:
                sheet.line((ox + x, oy + y0), (ox + x, oy + y1), width=2.2)
        if room in notes.get("nic", ()):
            for s in range(int(x0) - 280, int(x1), 26):  # hatching, clipped to the room
                p, q = max(s, x0), min(s + 280, x1)
                if p < q:
                    sheet.line((ox + p, oy + y0 + p - s), (ox + q, oy + y0 + q - s), width=0.4, grey=0.7)
        for tx, ty in TAGS.get(room, [((x0 + x1) / 2, (y0 + y1) / 2)]):
            if low + 40 < tx < high - 40:
                sheet.box(ox + tx - 16, oy + ty - 3, 32, 15, 0.8, grey=1, fill=True)
                sheet.box(ox + tx - 16, oy + ty - 3, 32, 15, 0.8)
                sheet.text(ox + tx, oy + ty + 1, room, 10, True, middle=True)
                for n, line in enumerate([name, *notes.get(room, ())]):
                    sheet.text(ox + tx, oy + ty - 14 - 10 * n, line, 7.5, middle=True)
        if room in ("101", "102", "107", "108", "103"):
            tables(sheet, room, floor[room], ox, oy, (low, high))
        for kind, x, y, inward, state in floor[room]:
            if low < x < high:
                symbol(sheet, kind, ox + x, oy + y, inward, state)
    for room in ROOMS:  # doors, over the walls
        x, y = door(room)
        if room != "100" and low < x < high:
            up = 1 if y >= 360 else -1
            sheet.box(ox + x - 14, oy + y - 2, 28, 4, fill=True, grey=1)
            sheet.line((ox + x - 14, oy + y), (ox + x - 14, oy + y + 28 * up), width=0.9)
            sheet.line(*[(ox + x - 14 + 28 * math.sin(t / 8 * math.pi / 2), oy + y + 28 * up * math.cos(t / 8 * math.pi / 2)) for t in range(9)], width=0.4)
    for n, x in enumerate((0, 230, 500, 780, 1080, 1340, 1600), 1):
        if low <= x <= high:
            sheet.line((ox + x, oy + 644), (ox + x, oy + 664), width=0.4, dash="6 2 1 2")
            sheet.circle(ox + x, oy + 674, 10)
            sheet.text(ox + x, oy + 670.5, str(n), 10, middle=True)
    sheet.line((ox + MATCH, oy - 40), (ox + MATCH, oy + 660), width=2.4, dash="18 4 4 4")
    other = "E-102" if west else "E-101"
    sheet.text(ox + MATCH + (6 if west else -112), oy - 36, f"FOR REFERENCE, SEE {other}", 7.5, True)
    sheet.text(ox + MATCH + (-128 if west else 8), oy - 36, f"MATCH LINE, SHEET {other}", 7.5, True)
    return sheet


def enlarged(number: str, title: str, room: str, drawn: list, k: float, revision: str, date: str, tag: str, cloud: bool = False, stamp: str = ""):
    """One room at a larger scale."""
    sheet = frame(number, title, revision, date, ["See E-001 for the legend", "and the notes."])
    _, x0, y0, x1, y1 = ROOMS[room]
    ox, oy = 505 - k * (x1 - x0) / 2, 420 - k * (y1 - y0) / 2
    at = lambda x, y: (ox + k * (x - x0), oy + k * (y - y0))  # noqa: E731
    sheet.line(at(x0, y0), at(x1, y0), at(x1, y1), at(x0, y1), width=2.6, close=True)
    dx, dy = at(*door(room))
    sheet.box(dx - 14 * k, dy - 3, 28 * k, 6, fill=True, grey=1)
    sheet.line((dx - 14 * k, dy), (dx - 14 * k, dy + 28 * k), width=0.9)
    for kind, x, y, inward, state in drawn:
        symbol(sheet, kind, *at(x, y), inward, state, k)
    cx, cy = at((x0 + x1) / 2, (y0 + y1) / 2)
    sheet.text(cx, cy, tag, 14, True, middle=True)
    if cloud:
        sheet.cloud(ox - 26, oy - 26, k * (x1 - x0) + 52, k * (y1 - y0) + 52, 24)
    if stamp:
        sheet.text(505, oy - 60, stamp, 13, True, middle=True)
    return sheet


def notes_sheet(sketch: str):
    sheet = frame("E-001", "LEGEND, NOTES|AND SHEET LIST", "2", "30 October 2026")
    sheet.text(50, 780, "LEGEND", 13, True)
    names = {"duplex": "Duplex receptacle", "gfci": "Duplex receptacle with ground fault protection (GFCI)", "quad": "Quadruplex receptacle", "data": "Data outlet", "floor_box": "Floor box"}
    for n, (kind, name) in enumerate(names.items()):
        y = 745 - 34 * n
        for x, state in ((70, "new"), (130, "existing"), (190, "deleted")):
            symbol(sheet, kind, x, y, (1, 0) if kind == "gfci" else (0, 1), state, 1.25)
        sheet.text(235, y - 3, name, 10)
    sheet.text(56, 563, "new", 8)
    sheet.text(112, 563, "existing", 8)
    sheet.text(174, 563, "deleted", 8)
    sheet.text(50, 520, "NOTES", 13, True)
    lines = ["1. Only new devices are supplied. Devices drawn dashed exist and stay. Devices that are crossed out are deleted.",
             "2. Rooms marked N.I.C. are not in the contract. Nothing drawn in them is supplied.",
             "3. The plan is split over sheets E-101 and E-102 at a match line. What a sheet shows beyond the match line is for reference and is supplied under the other sheet.",
             "4. The devices of rooms marked TYP. are drawn once, on the enlarged plan they refer to. Every such room gets all devices of that plan. Mirrored rooms get the same.",
             "5. A sketch (ASK) that has been issued replaces the part of the plan that it shows. A sketch that has not been issued has no effect.",
             "6. Where the device schedule and the drawings differ, the drawings govern.",
             "7. On the plans, symbols are turned to suit the wall they stand on. A ground fault receptacle always has the letters GFI beside it."]
    for n, line in enumerate(lines):
        sheet.text(50, 496 - 20 * n, line, 10)
    sheet.text(50, 350, "SHEET LIST", 13, True)
    sheet.table(50, 338, [90, 330, 80, 130], [["Sheet", "Title", "Revision", "Date"], ["E-001", "Legend, notes and sheet list", "2", "30 October 2026"], ["E-101", "Plan, west part", "2", "30 October 2026"],
                                             ["E-102", "Plan, east part", "2", "30 October 2026"], ["E-401", "Enlarged plan of a typical study room", "2", "30 October 2026"], ["E-601", "Device schedule", "1", "2 October 2026"],
                                             ["ASK-02", f"Sketch, room 103 ({sketch})", "-", "14 November 2026"]], 20, 9.5)
    return sheet


def schedule_sheet(schedule: dict):
    sheet = frame("E-601", "DEVICE SCHEDULE", "1", "2 October 2026")
    sheet.text(50, 780, "DEVICE SCHEDULE, NEW DEVICES", 13, True)
    head = ["Room", "Name", "Duplex", "GFCI", "Quad", "Data", "Floor box"]
    sheet.table(50, 765, [60, 200, 80, 80, 80, 80, 80], [head] + [[r, ROOMS[r][0].title().replace("'S", "'s"), *(n or "-" for n in row)] for r, row in schedule.items()], 26, 10.5)
    return sheet


# ---------------------------------------------------------------- the case

def order(counts: dict) -> list:
    out = []
    for i, kind in enumerate(DEVICES):
        count = sum(row[i] for row in counts.values())
        spares = max(LEAST, math.ceil(count * SPARE - 1e-9))
        cartons = math.ceil((count + spares) / PER_CARTON[kind])
        out.append([kind, count, spares, cartons, cartons * PER_CARTON[kind]])
    return out


def differences(schedule: dict, counts: dict) -> list:
    return [[r, DEVICES[i], schedule[r][i], counts[r][i]] for r in ROOMS for i in range(5) if schedule[r][i] != counts[r][i]]


def output(schedule: dict, counts: dict, reported=None) -> tuple:
    rows = order(counts)
    files = {COUNT: to_csv([["room", *DEVICES]] + [[r, *row] for r, row in counts.items()]),
             DIFFERENCES: to_csv([["room", "device", "schedule_qty", "drawing_qty"]] + (differences(schedule, counts) if reported is None else reported)),
             ORDER: to_csv([["device", "count", "spares", "cartons", "order_qty"]] + rows)}
    return files, f"The order is {sum(r[3] for r in rows)} cartons."


META = {"family": FAMILY, "version": 2, "discipline": "electrical", "group": "hard", "tags": ["drawings", "evidence", "calculation"],
        "deliverables": {"count": {"path": COUNT, "kind": "csv"}, "differences": {"path": DIFFERENCES, "kind": "csv"}, "order": {"path": ORDER, "kind": "csv"}},
        "workspace_needs": ["python3", "a PDF reader"], "budget": {"agent_timeout_sec": 2400}}


def one(letter: str, seed: int, wanted: dict, typical: tuple, deleted: dict, added: dict, issued: bool, wrong: dict, meta: dict) -> None:
    rng = random.Random(seed)
    floor = {room: furnish(rng, room, *wanted.get(room, ({}, {}))) for room in ROOMS}
    study, sketch = furnish(rng, "109", *wanted["typical"]), revise(rng, "103", floor["103"], deleted, added)
    beyond = {r: [d for d in floor[r] if d[4] == "new" and (MATCH - STRIP < d[1] < MATCH + STRIP)] for r in ("100", "107")}
    assert all(any(d[1] < MATCH for d in found) and any(d[1] > MATCH for d in found) for found in beyond.values()), "the strips beyond the match line show nothing"
    status = "issued" if issued else "preliminary, not issued"
    counts = {r: tally(study if r in typical else sketch if r == "103" and issued else [] if r == "113" else floor[r]) for r in ROOMS}
    schedule = {r: [wrong.get((r, k), counts[r][i]) for i, k in enumerate(DEVICES)] for r in ROOMS}
    old = tally(floor["103"])
    for i, kind in enumerate(DEVICES):  # the schedule is older than the sketch
        schedule["103"][i] = wrong.get(("103", kind), old[i])
    twice = {r: [a + b for a, b in zip(counts[r], tally(beyond[r]))] for r in beyond}
    misread = {r: [[tally(study if r in typical else sketch if r == "103" and issued else floor[r], ("new", "existing")), "missed_exclusion", "existing devices were counted"]] for r in ROOMS if r != "113"}
    misread["113"] = [[tally(floor["113"]), "missed_exclusion", "the room is not in the contract"]]
    misread["103"] += [[tally(sketch, ("new", "deleted")), "missed_exclusion", "deleted devices were counted"]] if issued else []
    misread["103"].append([old, "wrong_revision", "the plan was used although the sketch replaces it"] if issued else [tally(sketch), "wrong_revision", "the sketch has not been issued"])
    for r in beyond:
        misread[r] += [[twice[r], "wrong_scope", "what lies beyond the match line was counted on both sheets"],
                       [tally([d for d in floor[r] if d[1] < MATCH + STRIP]), "wrong_scope", "only the part on sheet E-101 was counted"], [tally([d for d in floor[r] if d[1] > MATCH - STRIP]), "wrong_scope", "only the part on sheet E-102 was counted"]]
    for r in typical:
        misread[r].append([[0] * 5, "missing_item", "the enlarged plan was not counted for this room"])
    for r in ROOMS:
        misread[r].append([schedule[r], "followed_submitted_value", "copied from the schedule"])
        misread[r] = [m for m in misread[r] if m[0] != counts[r]]
    notes = {"nic": ("113",), "113": ["N.I.C."], **{r: ["TYP., SEE 1/E-401"] + (["MIRRORED"] if r in ("110", "112") else []) for r in typical}}
    sheets = [notes_sheet(status), plan("E-101", floor, notes), plan("E-102", floor, notes), enlarged("E-401", "1  TYPICAL|STUDY ROOM", "109", study, 2.1, "2", "30 October 2026", "TYPICAL STUDY"), schedule_sheet(schedule),
              enlarged("ASK-02", f"SKETCH, ROOM 103|{'ISSUED' if issued else 'PRELIMINARY'}", "103", sketch, 1.9, "-", "14 November 2026", "103", True, "" if issued else "PRELIMINARY, NOT ISSUED. FOR DISCUSSION ONLY.")]
    assert sum(map(sum, counts.values())) > 90
    files, say = output(schedule, counts)
    copied, copied_say = output(schedule, {r: row[:] for r, row in schedule.items()})
    careless = {**counts, **{r: misread[r][0][0] for r in ("102", "105") if misread[r][0][2].startswith("existing")}, "113": misread["113"][0][0]}
    skipped = {**counts, **{r: [0] * 5 for r in typical}, "107": tally([d for d in floor["107"] if d[1] < MATCH + STRIP])}
    status_wrong = {**counts, "103": old if issued else tally(sketch)}
    print(letter, {r: c for r, c in counts.items()}, "differences", len(differences(schedule, counts)), "in", len({d[0] for d in differences(schedule, counts)}), "rooms;", say)
    write_case(f"{FAMILY}{letter}", brief=brief(BRIEF), meta={**META, **meta}, inputs={"drawings.pdf": pdf.write(sheets), "purchasing.md": text(PURCHASING)},
               expected={"counts": counts, "schedule": schedule, "misread": misread, "purchasing": {"per_carton": PER_CARTON, "spare": SPARE, "least": LEAST},
                         "read_by_eye": ["cartons"], "values": {"cartons": value(sum(r[3] for r in order(counts)), 0.01)}},
               samples={"pass-reference": sample("pass", files, "Counted sheet by sheet.", message=say),
                        "fail-copied-schedule": sample("fail", copied, "The old schedule was copied, so nothing differs from it.", "followed_submitted_value", message=copied_say),
                        "fail-everything-drawn": sample("fail", *_with(output(schedule, careless), "Existing devices and those outside the contract were counted.", "missed_exclusion")),
                        "fail-one-sheet": sample("fail", *_with(output(schedule, skipped), "The enlarged plan and the second sheet were skipped.", "wrong_scope", ["missing_item"])),
                        "fail-sketch": sample("fail", *_with(output(schedule, status_wrong), "The status of the sketch was not noticed.", "wrong_revision"))})


def _with(made: tuple, why: str, reason: str, also: list = ()) -> tuple:
    files, say = made
    return files, why, reason, also, None, say


def build() -> None:
    one("a", 13, {"100": ({"duplex": 9, "data": 2}, {"duplex": 3}), "101": ({"duplex": 4, "data": 2, "floor_box": 2}, {"duplex": 2}), "102": ({"duplex": 5, "quad": 3, "data": 6, "floor_box": 1}, {"duplex": 2, "data": 1}),
                  "103": ({"duplex": 8, "data": 4, "floor_box": 4}, {"duplex": 2}), "104": ({"duplex": 4, "quad": 2, "data": 4}, {}), "105": ({"duplex": 2, "gfci": 2}, {"duplex": 5, "gfci": 1}),
                  "106": ({"duplex": 2, "gfci": 5}, {}), "107": ({"duplex": 13, "gfci": 2, "data": 7, "floor_box": 5}, {"duplex": 3, "data": 2}), "108": ({"duplex": 6, "gfci": 3, "quad": 6, "data": 5}, {"quad": 2}),
                  "113": ({"duplex": 5, "gfci": 4, "data": 2}, {}), "114": ({"duplex": 3, "data": 1}, {"duplex": 1}), "typical": ({"duplex": 3, "quad": 1, "data": 3}, {"duplex": 1})},
        STUDIES, {"duplex": 3, "floor_box": 2}, {"quad": 4, "data": 2}, True,
        {**{(r, "data"): 2 for r in STUDIES}, ("107", "duplex"): 9, ("107", "floor_box"): 4, ("105", "duplex"): 7, ("100", "duplex"): 8, ("113", "duplex"): 5, ("113", "gfci"): 4, ("113", "data"): 2},
        {"title": "Device count over five drawings and an issued sketch", "variant": {"kind": "base"}})
    one("c", 19, {"100": ({"duplex": 8, "data": 3}, {"duplex": 4}), "101": ({"duplex": 5, "data": 1, "floor_box": 3}, {"data": 1}), "102": ({"duplex": 4, "quad": 4, "data": 5, "floor_box": 2}, {"duplex": 3}),
                  "103": ({"duplex": 7, "quad": 1, "data": 5, "floor_box": 3}, {"duplex": 2}), "104": ({"duplex": 5, "quad": 1, "data": 3}, {"duplex": 1}), "105": ({"duplex": 1, "gfci": 3}, {"duplex": 4}),
                  "106": ({"duplex": 3, "gfci": 4}, {"gfci": 1}), "107": ({"duplex": 12, "gfci": 1, "data": 8, "floor_box": 6}, {"duplex": 4}), "108": ({"duplex": 7, "gfci": 2, "quad": 5, "data": 6}, {"duplex": 1, "quad": 1}),
                  "112": ({"duplex": 2, "gfci": 1, "data": 2}, {"duplex": 2}), "113": ({"duplex": 6, "gfci": 3, "quad": 1}, {}), "114": ({"duplex": 4}, {"data": 1}), "typical": ({"duplex": 4, "data": 2}, {"data": 1})},
        STUDIES[:3], {"duplex": 2, "data": 1}, {"quad": 3, "floor_box": 1}, False,
        {**{(r, "duplex"): 3 for r in STUDIES[:3]}, ("112", "duplex"): 4, ("112", "gfci"): 0, ("107", "data"): 6, ("105", "duplex"): 5, ("100", "data"): 2, ("103", "quad"): 0, ("113", "duplex"): 6, ("113", "gfci"): 3},
        {"title": "Other devices, one study room drawn on the plan, and a sketch that was not issued", "checker_from": f"{FAMILY}a",
         "variant": {"kind": "meaning_changing", "of": f"{FAMILY}a", "what": "Other devices in every room, study 4 is drawn on the plan, and the sketch for room 103 is preliminary",
                     "changed": ["counts", "schedule", "cartons"], "unchanged": ["purchasing"]}})


if __name__ == "__main__":
    build()
