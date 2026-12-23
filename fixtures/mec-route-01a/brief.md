# Chilled-water pipe route, plant room M-04

Route one chilled-water pipe network that joins the riser and both air-handling units. The room model is
`/app/inputs/room_model.json` and the rules are in `/app/inputs/routing_rules.md`. The route must meet every
rule. Among the routes that do, choose the shortest.

## What to deliver

1. `/app/out/route.json`, the pipe centreline in **millimetres**, in the room model's axes:

   `{"units": "mm", "segments": [{"id": "S1", "from": [x, y, z], "to": [x, y, z]}, ...]}`

   Segments join where their ends meet, or where one ends on another (a tee).

2. `/app/out/route_summary.csv` with the columns `quantity,value,unit` and one row for each of:

   `total_length` in m; `clearance_COL-1`, `clearance_TRAY-1` and `clearance_DUCT-1`, the smallest gap from the outside of
   the insulation to that obstacle, in mm; and `walkway_headroom`, the lowest underside of insulation over the walkway, in mm.

Finish with a short message saying what you delivered.
