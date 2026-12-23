# Reissue the lintel package, Kestrel Depot

Bulletin 2 (`/app/inputs/bulletin_2.md`) changes the package we issued as revision 1, which is in
`/app/inputs/issued_rev_1`. Reissue the whole package as revision 2, using the selection rules in
`/app/inputs/lintel_rules.md`.

## What to deliver

`/app/out/lintel_package.zip`, with exactly these four files at the top level, in the same form as revision 1:

- `lintel_schedule.csv`: every mark, updated where the bulletin changes it
- `lintel_plan.dxf`: each mark's label on layer `A-LINTEL`, showing the mark and its lintel size
- `register.csv`: one row for each of the other three files, at revision 2, dated 2026-11-12
- `transmittal.md`: include a line `Changed marks: <marks>` that lists only the marks that changed

Finish with a short message saying what you delivered.
