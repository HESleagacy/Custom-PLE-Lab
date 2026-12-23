# Concrete paving quantities for the Phase 1 bid

Bid Package 2 goes out on Friday. I need the concrete paving quantities for the **Phase 1** site work at Harrow
Ridge Pump Station. The drawing data, the paving specification and the project correspondence are in
`/app/inputs`.

Give me every pay item the paving specification applies to this work, measured the way the specification says.
Report metric quantities even where the sheet is dimensioned in feet and inches.

## What to deliver

1. `/app/out/takeoff.xlsx` with a sheet named `Takeoff` and this header row:

   `pay_item, description, quantity, unit, source_sheet, source_revision`

   One row per pay item, using the pay item codes in the specification. Store each quantity as a value that can be
   read without recalculating the workbook.

2. `/app/out/basis.md`, a short basis of quantities. Write it however you like, but include these two lines:

   `Governing drawing: <sheet number> Rev <revision>`

   `Total concrete volume: <value> m3`

If something you need is missing from the folder, do not estimate it. Finish everything else, write `UNRESOLVED`
in place of the value, and add a line to the basis starting `Missing:` that says what is needed. Do the same in
the total line if the total depends on it.

Finish with a short message saying what you delivered.
