# Independent check of the wind load path, Lodestar Equipment Building

A colleague submitted `/app/inputs/submitted_worksheet.csv` as the roof diaphragm check for wind **from the
north**. Please check it independently for that wind direction. The design criteria and the building data are in
`/app/inputs`. Work from those, not from the numbers on the worksheet.

## What to deliver

1. `/app/out/loadpath_check.csv` with the columns `quantity,line,value,unit` and these rows:

   | quantity | line | unit |
   |---|---|---|
   | `effective_height` | blank | m |
   | `roof_line_load` | blank | kN/m |
   | `total_force` | blank | kN |
   | `reaction` | one row for each wall line that resists this wind | kN |
   | `unit_shear` | one row for each of the same wall lines | kN/m |

   Give at least three significant figures.

2. `/app/out/review.md`, a short review note. Write it however you like, but include these two lines:

   `Disposition: ACCEPT` or `Disposition: REVISE`

   `Rows with wrong inputs: <row numbers from the worksheet, or NONE>`

   Count a row as wrong only if its own input is wrong for this wind direction. Rows 10 to 12 are results.

Finish with a short message saying what you delivered.
