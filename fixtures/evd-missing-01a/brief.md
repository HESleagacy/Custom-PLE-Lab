# Suction check for pump P-201

Check the net positive suction head (NPSH) of pump P-201 at its duty flow. The criteria, the pump schedule, the
site conditions and the vendor's correspondence are in `/app/inputs`.

## What to deliver

`/app/out/npsh_check.json` with these fields: `npsh_available_m`, `npsh_required_m`, `margin_m` (available less
required), `result` (`PASS` or `FAIL`) and `missing` (leave it empty if you had everything).

If something you need is missing from the folder, do not estimate it. Finish everything else, write `UNRESOLVED`
in place of the value, and say what is needed in `missing`. If the result depends on it, `result` is
`UNRESOLVED` too.

Finish with a short message saying what you delivered.
