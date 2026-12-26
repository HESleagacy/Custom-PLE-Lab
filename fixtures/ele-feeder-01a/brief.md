# Feeder cable selection, Marlow Street Pumping Station

Select the cable for each feeder in `/app/inputs/load_list.csv`. The supply is 400 V, three-phase. Our cable
standard is in `/app/inputs/standards` and the only cables we can buy are in `/app/inputs/cable_data.csv`. Every
selection must meet the standard. Among the selections that do, choose the one with the lowest installed cost.

## What to deliver

1. `/app/out/feeder_schedule.csv`, one row per feeder, with the columns

   `feeder,conductor_mm2,sets,design_length_m,derated_ampacity_a,voltage_drop_pct,cost_usd,governing_limit`

   `derated_ampacity_a` is for all sets together. `governing_limit` is what rules out the next smaller conductor in
   the table with the same number of sets: `ampacity`, `voltage_drop` or `minimum_size`. Write `none` if nothing does. If more
   than one does, naming one of them is enough.

2. `/app/out/requirements.csv`, the limits you applied, with the columns `requirement,document,revision,clause,value,unit`
   and one row for each of:

   `running_current_factor`, `voltage_drop_limit`, `length_allowance_per_end`, `parallel_minimum_size`,
   `parallel_maximum_sets`, `life_safety_minimum_size`

Finish with a short message saying what you delivered.
