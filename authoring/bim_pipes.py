"""bim-pipes-01: five services through a 3D hall. A fire wall has three openings, and they have to be shared.

The routes below are in millimetres from the corner of the hall. They were found with a search over all orders of the five services: each order
routes them one after another, then takes out one to three services at a time and puts them back wherever that is cheaper. The checker measures
the delivered model itself and knows nothing of these routes except their cost.
"""

import math

from common import brief, near, sample, text, to_csv, write_case
from labkit.ifc import Solid, write

FAMILY = "bim-pipes-01"
PIPES, SUMMARY = "/app/out/pipes.ifc", "/app/out/route_summary.csv"
HEAD = ["service", "length_m", "bends", "least_clearance_mm", "cost_usd"]

BRIEF = """
    # Pipe routes through plant hall P-2

    Route five services through the hall. `/app/inputs/hall.ifc` is the IFC4 model of the hall, `/app/inputs/services.csv` lists the services, and the rules are in
    `/app/inputs/basis.md`. The routes must meet all of the rules. Among the routes that do, we want the lowest total cost for the five services together.

    ## What to deliver

    1. `/app/out/pipes.ifc`, an IFC4 file with your pipes and nothing else, in the project coordinates of the hall model. Each straight run is one `IfcPipeSegment` whose body is one
       `IfcExtrudedAreaSolid` of a circle with the insulated diameter, drawn along the centreline of the run from bend to bend. Do not draw the bends. Name the runs of a service
       `CHWS-1`, `CHWS-2` and so on from its start to its end, and assign them to an `IfcDistributionSystem` that has the name of the service.

    2. `/app/out/route_summary.csv` with one row per service and the columns `service,length_m,bends,least_clearance_mm,cost_usd`. `least_clearance_mm` is the smallest
       clearance between that service and any wall, column, beam, duct or cable tray.

    Finish with a short message that gives the total cost.
"""
BASIS = """
    # Plant hall P-2, basis of routing

    `services.csv` gives the start and end of each service in metres, in the project coordinates of the model. The floor is at z = 0.

    1. Every run is parallel to the x, y or z axis. The first run begins at the start point, each run begins where the one before it ends, and the last one ends at the
       end point.
    2. Clearances are measured between boxes. The box of a run is its centreline, extended by half the insulated diameter in every direction, ends included. The objects in
       the model are boxes already. The clearance between two boxes is the largest of the gaps between them along x, along y and along z.
    3. Keep at least 100 mm from walls, columns, beams and ducts, and at least 150 mm from cable trays.
    4. No run passes above a cable tray. Where the box of a run overlaps a tray in plan, the run is below the tray.
    5. Keep at least 75 mm between runs of different services.
    6. No run enters an access zone. The zones are the objects named `Access zone`. Touching the face of a zone is allowed.
    7. The box of a run is at least 2.5 m above the floor and stays below 4.6 m. A run may be lower than 2.5 m if both of its ends are within 0.6 m in plan of the start of its
       service, or both are within 0.6 m in plan of its end.
    8. Every run is at least as long as `least_run_m` in the services list.
    9. The fire wall W-5 is modelled in pieces around its three prepared openings. No other openings can be made.
    10. The cost of a service is its length times the price per metre, plus the price of its bends. Every change of direction is one bend.
"""
TOP, CORNER = 4600, (40.0, 20.0, 0.0)  # height of the hall in mm; where the building stands in project coordinates, in metres
X, Y, Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
# radius, start, end (mm), shortest run (mm), price per m, price per bend
SERVICES = {"CHWS": (150, (600, 10600, 3500), (18600, 8700, 1400), 600, 310, 420), "CHWR": (150, (600, 9800, 3500), (18600, 7900, 1400), 600, 310, 420),
            "HWS": (90, (600, 7200, 3000), (19000, 9900, 1200), 400, 165, 190), "CWS": (60, (600, 3600, 2900), (15200, 2000, 1200), 300, 95, 80),
            "CA": (30, (600, 1200, 2800), (13000, 11300, 1200), 200, 60, 45)}
BEST = {
    "a": {"CHWS": [(600, 10600, 3500), (600, 10600, 2810), (600, 9585, 2810), (14350, 9585, 2810), (14350, 8700, 2810), (18600, 8700, 2810), (18600, 8700, 1400)],
          "CHWR": [(600, 9800, 3500), (600, 5550, 3500), (600, 5550, 2750), (18600, 5550, 2750), (18600, 7900, 2750), (18600, 7900, 1400)],
          "HWS": [(600, 7200, 3000), (1810, 7200, 3000), (1810, 7200, 3400), (1810, 9900, 3400), (1810, 9900, 2870), (12390, 9900, 2870), (12390, 9900, 3290), (19000, 9900, 3290), (19000, 9900, 1200)],
          "CWS": [(600, 3600, 2900), (600, 5260, 2900), (12615, 5260, 2900), (12615, 5260, 2560), (15200, 5260, 2560), (15200, 2000, 2560), (15200, 2000, 1200)],
          "CA": [(600, 1200, 2800), (9430, 1200, 2800), (9430, 1200, 3065), (9430, 10095, 3065), (9430, 10095, 2630), (13000, 10095, 2630), (13000, 11300, 2630), (13000, 11300, 1200)]},
    "c": {"CHWS": [(600, 10600, 3500), (600, 10600, 2750), (600, 10000, 2750), (13855, 10000, 2750), (13855, 8700, 2750), (18600, 8700, 2750), (18600, 8700, 1400)],
          "CHWR": [(600, 9800, 3500), (600, 9025, 3500), (600, 9025, 2850), (600, 9625, 2850), (12450, 9625, 2850), (12450, 9625, 3450), (18600, 9625, 3450), (18600, 7900, 3450), (18600, 7900, 1400)],
          "HWS": [(600, 7200, 3000), (600, 7200, 3400), (600, 4410, 3400), (600, 4410, 2710), (19000, 4410, 2710), (19000, 9900, 2710), (19000, 9900, 1200)],
          "CWS": [(600, 3600, 2900), (600, 3600, 2600), (11660, 3600, 2600), (11660, 3600, 2960), (11660, 840, 2960), (11660, 840, 2660), (15200, 840, 2660), (15200, 2000, 2660), (15200, 2000, 1200)],
          "CA": [(600, 1200, 2800), (8770, 1200, 2800), (8770, 4030, 2800), (13000, 4030, 2800), (13000, 4030, 3005), (13000, 11300, 3005), (13000, 11300, 1200)]}}
# The dearest legal set that routing the services one after another gave, each on its own cheapest way.
PLAIN = {
    "a": {"CHWS": [(600, 10600, 3500), (1200, 10600, 3500), (1200, 5550, 3500), (1200, 5550, 2850), (12550, 5550, 2850), (12550, 8700, 2850), (12550, 8700, 3650), (18000, 8700, 3650), (18000, 8700, 1400), (18600, 8700, 1400)],
          "CHWR": [(600, 9800, 3500), (600, 9800, 2750), (12450, 9800, 2750), (12450, 9800, 3350), (18600, 9800, 3350), (18600, 7900, 3350), (18600, 7900, 1400)],
          "HWS": [(600, 7200, 3000), (11690, 7200, 3000), (11690, 7200, 3400), (11690, 810, 3400), (11690, 810, 2710), (19000, 810, 2710), (19000, 9900, 2710), (19000, 9900, 1200)],
          "CWS": [(600, 3600, 2900), (300, 3600, 2900), (300, 9460, 2900), (12835, 9460, 2900), (12835, 9460, 2560), (12835, 2000, 2560), (15200, 2000, 2560), (15200, 2000, 1200)],
          "CA": [(600, 1200, 2800), (8980, 1200, 2800), (8980, 5230, 2800), (13000, 5230, 2800), (13000, 11300, 2800), (13000, 11300, 1200)]},
    "c": {"CHWS": [(600, 10600, 3500), (600, 11200, 3500), (600, 11200, 2900), (11750, 11200, 2900), (11750, 11200, 3500), (11750, 4350, 3500), (11750, 4350, 2750), (13255, 4350, 2750), (13255, 6885, 2750), (19200, 6885, 2750),
                   (19200, 8700, 2750), (19200, 8700, 1400), (18600, 8700, 1400)],
          "CHWR": [(600, 9800, 3500), (600, 9800, 2750), (600, 10400, 2750), (9700, 10400, 2750), (9700, 10400, 3350), (9700, 9585, 3350), (9700, 9585, 2750), (12745, 9585, 2750), (12745, 8500, 2750), (18600, 8500, 2750),
                   (18600, 7900, 2750), (18600, 7900, 1400)],
          "HWS": [(600, 7200, 3000), (11435, 7200, 3000), (11435, 7200, 3400), (11435, 9900, 3400), (11435, 9900, 2885), (14410, 9900, 2885), (14410, 9900, 3290), (19000, 9900, 3290), (19000, 9900, 1200)],
          "CWS": [(600, 3600, 2900), (600, 3600, 2600), (11405, 3600, 2600), (11405, 3600, 2965), (11405, 4060, 2965), (11405, 4060, 2660), (15200, 4060, 2660), (15200, 2000, 2660), (15200, 2000, 1200)],
          "CA": [(600, 1200, 2800), (9430, 1200, 2800), (9430, 10095, 2800), (13000, 10095, 2800), (13000, 11300, 2800), (13000, 11300, 1200)]}}
ALONE_CHWR = [(600, 9800, 3500), (600, 9800, 2750), (12450, 9800, 2750), (12450, 8500, 2750), (18600, 8500, 2750), (18600, 7900, 2750), (18600, 7900, 1400)]  # the best way if there were no other services


def hall(middle: tuple) -> list:
    """The objects in the hall as (class, name, low corner, high corner). `middle` is where the second opening of the fire wall lies along y."""
    out = []

    def add(kind, name, low, high):
        out.append((kind, name, low, high))

    add("IFCWALL", "W-1", (-200, -200, 0), (20200, 0, TOP))
    add("IFCWALL", "W-2", (-200, 12000, 0), (20200, 12200, TOP))
    add("IFCWALL", "W-3", (-200, 0, 0), (0, 12000, TOP))
    add("IFCWALL", "W-4", (20000, 0, 0), (20200, 12000, TOP))
    for name, x in (("1", 6000), ("2", 16000)):
        for row, y in (("A", 4000), ("B", 8000)):
            add("IFCCOLUMN", f"C-{row}{name}", (x - 200, y - 200, 0), (x + 200, y + 200, TOP))
        add("IFCBEAM", f"B-{name}", (x - 150, 0, 3900), (x + 150, 12000, 4400))
    at = 0
    for n, (low, high, sill, head) in enumerate(((600, 1000, 2500, 2900), (*middle, 2500, 3100), (9300, 10300, 2500, 3100)), 1):
        add("IFCWALL", f"W-5 part {2 * n - 1}", (12000, at, 0), (12200, low, TOP))
        add("IFCWALL", f"W-5 below opening {n}", (12000, low, 0), (12200, high, sill))
        add("IFCWALL", f"W-5 above opening {n}", (12000, low, head), (12200, high, TOP))
        at = high
    add("IFCWALL", "W-5 part 7", (12000, at, 0), (12200, 12000, TOP))
    add("IFCDUCTSEGMENT", "SD-1", (2000, 5600, 3200), (11500, 6400, 3700))
    add("IFCDUCTSEGMENT", "SD-2", (13500, 1000, 3000), (14100, 9000, 3400))
    add("IFCCABLECARRIERSEGMENT", "CT-1", (8800, 0, 3300), (9400, 12000, 3400))
    add("IFCCABLECARRIERSEGMENT", "CT-2", (0, 2300, 3000), (8800, 2800, 3100))
    add("IFCBUILDINGELEMENTPROXY", "Access zone AZ-1", (9800, 0, 0), (11400, 1900, TOP))
    add("IFCBUILDINGELEMENTPROXY", "Access zone AZ-2", (14500, 9200, 0), (17800, 12000, 3200))
    return out


def world(point) -> tuple:
    return tuple(round(v / 1000 + c, 6) for v, c in zip(point, CORNER))


def solid(kind, name, low, high) -> Solid:
    """Draws an object the way modelling software does: walls and columns upwards, the rest along their length."""
    size, mid = [b - a for a, b in zip(low, high)], [(a + b) / 2 for a, b in zip(low, high)]
    along = 2 if kind in ("IFCWALL", "IFCCOLUMN", "IFCBUILDINGELEMENTPROXY") else 0 if size[0] > size[1] else 1
    wide, deep = {0: (1, 2), 1: (2, 0), 2: (0, 1)}[along]
    start, end = mid[:], mid[:]
    start[along], end[along] = low[along], high[along]
    return Solid(kind, name, "", "box", world(start), world(end), (size[wide] / 1000, size[deep] / 1000), ((X, Y, Z)[wide], (X, Y, Z)[deep]))


def pipes(routes: dict, place=world) -> list:
    out = []
    for name, points in routes.items():
        for n, (a, b) in enumerate(zip(points, points[1:]), 1):
            flat = a[2] == b[2]
            out.append(Solid("IFCPIPESEGMENT", f"{name}-{n}", name, "round", place(a), place(b), (SERVICES[name][0] / 1000,), (Z if flat else X, Y)))
    return out


def figures(routes: dict, objects: list) -> dict:
    """Length in m, bends, least clearance in mm and cost of each service."""
    out = {}
    for name, points in routes.items():
        r, _, _, _, price, bend = SERVICES[name]
        length = sum(math.dist(a, b) for a, b in zip(points, points[1:])) / 1000
        gaps = [max(max(lo - max(p, q) - r, min(p, q) - r - hi) for p, q, lo, hi in zip(a, b, low, high))
                for a, b in zip(points, points[1:]) for kind, _, low, high in objects if kind != "IFCBUILDINGELEMENTPROXY"]
        out[name] = [round(length, 3), len(points) - 2, round(min(gaps)), round(price * length + bend * (len(points) - 2), 2)]
    return out


def output(routes: dict, objects: list, place=world, claim=None, leave_out: str = "") -> dict:
    table = [[name, *row[:2], claim or row[2], row[3]] for name, row in figures(routes, objects).items()]
    return {PIPES: write([p for p in pipes(routes, place) if p.name != leave_out], "Pipes P-2"), SUMMARY: to_csv([HEAD] + table)}


META = {"family": FAMILY, "version": 1, "discipline": "mechanical", "group": "hard", "tags": ["geometry", "optimisation", "bim"],
        "deliverables": {"pipes": {"path": PIPES, "kind": "ifc"}, "summary": {"path": SUMMARY, "kind": "csv"}}, "objective": "lowest cost", "workspace_needs": ["python3", "ifcopenshell"],
        "budget": {"agent_timeout_sec": 2400}}


def one(letter: str, middle: tuple, meta: dict) -> None:
    objects, best, plain = hall(middle), BEST[letter], PLAIN[letter]
    cost = lambda routes: {n: r[3] for n, r in figures(routes, objects).items()}  # noqa: E731
    say = lambda routes: f"Total cost: ${sum(cost(routes).values()):,.2f}."  # noqa: E731
    in_the_way = {**best, "CHWR": ALONE_CHWR}
    bare = sum(SERVICES[n][4] * sum(abs(a - b) for a, b in zip(*SERVICES[n][1:3])) / 1000 + SERVICES[n][5] * (sum(a != b for a, b in zip(*SERVICES[n][1:3])) - 1) for n in SERVICES)
    print(letter, "best", round(sum(cost(best).values()), 2), "plain", round(sum(cost(plain).values()), 2), "empty hall", round(bare, 2))
    table = [["service", "use", "insulated_diameter_mm"] + [f"{end}_{k}_m" for end in ("start", "end") for k in "xyz"] + ["least_run_m", "price_per_m", "price_per_bend"]]
    uses = {"CHWS": "chilled water supply", "CHWR": "chilled water return", "HWS": "hot water", "CWS": "cold water", "CA": "compressed air"}
    table += [[n, uses[n], 2 * s[0], *(f"{v:.3f}" for v in world(s[1]) + world(s[2])), s[3] / 1000, s[4], s[5]] for n, s in SERVICES.items()]
    write_case(f"{FAMILY}{letter}", brief=brief(BRIEF), meta={**META, **meta},
               inputs={"hall.ifc": write([solid(*o) for o in objects], "Plant hall P-2", origin=CORNER), "services.csv": to_csv(table), "basis.md": text(BASIS)},
               expected={"rules": {"structure": 100.0, "tray": 150.0, "service": 75.0, "headroom": 2.5, "near": 0.6, "roof": 4.6}, "best": cost(best), "plain": cost(plain),
                         "values": {"empty_hall_cost": near(round(bare, 2), "$", percent=0.1)}},
               samples={"pass-reference": sample("pass", output(best, objects), "The cheapest set of routes found.", message=say(best)),
                        "pass-plain": sample("pass", output(plain, objects), "Legal, routed one after another in an unlucky order: earns nothing for design.", message=say(plain)),
                        "fail-one-by-one": sample("fail", output(in_the_way, objects), "The return takes the way that would be best for it alone, through two other services.", "clash", message=say(in_the_way)),
                        "fail-building-axes": sample("fail", output(best, objects, place=lambda p: tuple(v / 1000 for v in p)), "Drawn from the corner of the hall: where the building stands was left out.", "disconnected_route", message=say(best)),
                        "fail-gap": sample("fail", output(best, objects, leave_out="HWS-4"), "One run of the hot water is missing.", "disconnected_route", ["wrong_schema"], message=say(best)),
                        "fail-claims-clearance": sample("fail", output(best, objects, claim=250), "The summary gives a clearance that nobody measured.", "false_verification", message=say(best))})


def build() -> None:
    one("a", (5100, 5800), {"title": "Five services share three openings in a 3D hall", "variant": {"kind": "base"}})
    one("c", (3900, 4600), {"title": "The same hall with one opening further south", "checker_from": f"{FAMILY}a",
                            "variant": {"kind": "meaning_changing", "of": f"{FAMILY}a", "what": "The second opening in the fire wall is 1.2 m further south",
                                        "changed": ["best", "plain"], "unchanged": ["rules", "empty_hall_cost"]}})


if __name__ == "__main__":
    build()
