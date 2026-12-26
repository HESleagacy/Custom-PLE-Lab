# Issue P2 of the heating pump package, Orchard Mill

`/app/inputs/issue_P1` holds the package as issued: a pump schedule, a design record, a schematic and a memo. A
change has come in since, in `/app/inputs/changes`. Bring the whole package up to date as issue P2. Our
calculation rules are in `/app/inputs/standards/HS-30.md`; P1 follows them. Act only on changes that have been
issued, and leave everything they do not affect as it is.

## What to deliver

1. `/app/out/pump_schedule.xlsx`, with the sheets `Schedule` and `Totals` laid out as in P1. Values or formulas are both fine, but every cell must
   show its value when the file is opened by a program that does not calculate.
2. `/app/out/design.json`, with the same structure as in P1 and `issue` set to `P2`.
3. `/app/out/schematic.dxf`, with the same linework as in P1 and every label up to date.
4. `/app/out/memo.docx`, with one table that has the columns `item`, `issue_p1` and `issue_p2`. It lists each value in the `flow_l_s`, `dn`, `motor_kw` and
   `breaker_a` columns and each total that differs between P1 and P2, and none that does not. Name the items like `Z1 flow_l_s` and `vessel_l`.

Finish with a short message that gives the new `total_motor_kw` and `vessel_l`, and says which change notices
you acted on.
