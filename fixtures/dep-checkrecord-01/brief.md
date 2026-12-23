# Correct and check the anchor bolt schedule

One row of `/app/inputs/bolt_schedule.csv` breaks the rules in `/app/inputs/bolt_rules.md`. Correct it with the
smallest embedment that complies. Then run our checker on the result:

`python3 /app/inputs/check_schedule.py <schedule.csv> <record.json>`

## What to deliver

1. `/app/out/bolt_schedule.csv`, sorted by mark, with a fifth column `remark` that says `revised` on the row you corrected and is
   empty on the others.

2. `/app/out/check_record.json`, the checker's record for the schedule exactly as you deliver it.

Finish with a short message saying what you delivered.
