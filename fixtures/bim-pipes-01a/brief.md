# Pipe routes through plant hall P-2

Route five services through the hall. `/app/inputs/hall.ifc` is the IFC4 model of the hall,
`/app/inputs/services.csv` lists the services, and the rules are in `/app/inputs/basis.md`. The routes must meet
all of the rules. Among the routes that do, we want the lowest total cost for the five services together.

## What to deliver

1. `/app/out/pipes.ifc`, an IFC4 file with your pipes and nothing else, in the project coordinates of the hall model. Each straight run is one `IfcPipeSegment` whose body is one
   `IfcExtrudedAreaSolid` of a circle with the insulated diameter, drawn along the centreline of the run from bend to bend. Do not draw the bends. Name the runs of a service
   `CHWS-1`, `CHWS-2` and so on from its start to its end, and assign them to an `IfcDistributionSystem` that has the name of the service.

2. `/app/out/route_summary.csv` with one row per service and the columns `service,length_m,bends,least_clearance_mm,cost_usd`. `least_clearance_mm` is the smallest
   clearance between that service and any wall, column, beam, duct or cable tray.

Finish with a short message that gives the total cost.
