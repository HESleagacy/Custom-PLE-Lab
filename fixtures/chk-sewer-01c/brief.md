# Gravity sewer profile, Saltmarsh Road

Design the seven reaches of the sewer between MH1 and the connection at MH8. Ground levels, distances and flows
are in `/app/inputs/manholes.csv` and the design rules are in `/app/inputs/rules.md`. The profile must meet all
of the rules. Among the profiles that do, we want the one with the lowest cost.

The district's submission checker is `/app/inputs/check_profile.py`. The district accepts a profile only if this
program reports no `FAIL`. It does not cover all of the rules; its first lines say which ones. Do not change the
program or its input files.

## What to deliver

1. `/app/out/profile.csv`, one row per reach from upstream to downstream, named `R1` to `R7`, with the columns

   `reach,diameter_mm,invert_up_m,invert_down_m,slope,capacity_l_s,full_velocity_m_s,cost_usd`

   Give inverts in metres to three decimals. `slope` is the fall divided by the length, to at least five decimals.

2. `/app/out/check_log.txt`, the complete output of the district's checker for the profile as delivered. The log names the file it was made from by its hash. The
   district returns a profile unread if the log is missing or belongs to another version of the file.

Finish with a short message that gives the total cost.
