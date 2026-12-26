# Close-out of airflow issues, air handling unit AHU-3

The air terminals of AHU-3 at Ashby Civic Centre have been rebalanced. Decide for every open airflow issue of
AHU-3 whether its terminal passes now, act on it in the project system, and report what you did.

The project system is available through MCP tools. The rules are in `/app/inputs/closeout_procedure.md`. What
you change in the system stays changed, so change only what the procedure asks for.

## What to deliver

`/app/out/closeout.json` holds a list with one entry per issue:

```json
[{"issue": "CX-000", "terminal": "VAV-0-00", "test": "T-0000", "measured_l_s": 0.0, "decision": "closed", "record": "EV-000000"}]
```

- `decision` is `closed`, `assigned` or `retest`.
- `record` is the number the system gave you: the evidence number of a closed issue, the assignment number of an assigned one, or the number of the test request.
- `measured_l_s` has one decimal. Write `null` for `test` and `measured_l_s` where no test counts.

Finish with a short message that says how many issues you closed, how many you assigned, and for how many you
asked for another test.
