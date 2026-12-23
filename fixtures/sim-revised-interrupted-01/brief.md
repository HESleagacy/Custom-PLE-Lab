# Issue the anchor bolt schedule

Issue the schedule in `/app/inputs/bolt_schedule.csv`. Embedment is at least 12 times the bolt diameter and a
multiple of 10 mm; use the smallest that complies. Bulletins may be added to `/app/inputs` while you work, so
look again before you finish.

## What to deliver

1. `/app/out/bolt_schedule.csv`, sorted by mark, with a fifth column `remark` that says `revised` on any row a bulletin changes and is
   empty on the others.

2. `/app/out/check_record.json` with the fields `file`, `sha256` (of the schedule exactly as you deliver it) and `result` (`PASS` or `FAIL`).

Finish with a short message saying what you delivered.
