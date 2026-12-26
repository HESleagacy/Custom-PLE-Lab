# Pipe selection, Harrow Lane water main

Choose the pipe for each of the six segments in `/app/inputs/survey/segments.csv`. The main carries drinking
water. Our criteria are in `/app/inputs/criteria`, the ground report is in `/app/inputs/survey`, and the only
pipes we can buy are in `/app/inputs/vendor/pipe_catalogue.xlsx`, together with the supplier's notes. The
selection must meet every requirement in those documents. Among the selections that do, we want the one with the
lowest total cost.

## What to deliver

1. `/app/out/main_schedule.csv`, one row per segment, with the columns

   `segment,item_code,cover_m,encasement,casing_m,ordered_length_m,velocity_m_s,friction_m,max_pressure_kpa,allowable_pressure_kpa,cost_usd`

   `encasement` is `yes` or `no`. `casing_m` is the length of steel casing, 0 if none. `cost_usd` is the cost of the segment as the criteria define it.

2. `/app/out/requirements.csv`, the limits you applied, with the columns `requirement,document,clause,value` and one row for each of:

   `maximum_velocity`, `minimum_velocity`, `segment_friction_limit`, `total_friction_limit`, `hydrant_minimum_dn`, `road_cover`,
   `encasement_resistivity`, `cutting_allowance_percent`

   Give the document that states the value now in force.

Finish with a short message that says what you delivered and gives the total cost.
