# Floor beam schedule, Tannery Wharf level 3

Choose a steel section for each beam mark in `/app/inputs/beams.csv`. The design basis is `/app/inputs/basis.md`
and the sections we can buy are in `/app/inputs/sections.csv`. Every beam must meet the design basis, and so
must the schedule as a whole. Among the schedules that do, we want the one with the lowest total cost as the
design basis defines it.

## What to deliver

`/app/out/beam_schedule.csv`, one row per mark, with the columns

`mark,section,camber_mm,moment_knm,moment_capacity_knm,live_deflection_mm,total_deflection_mm,frequency_hz,cost_usd`

`cost_usd` is the cost of all beams of that mark. `total_deflection_mm` is after camber.

Finish with a short message that gives the total cost, including the cost of the different sections.
