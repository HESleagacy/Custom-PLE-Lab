# Update the cooling load workbook

Change notice 14 (`/app/inputs/change_notice_14.md`) revises one input of `/app/inputs/cooling_loads.xlsx`.
Apply it and bring everything that depends on it up to date. Leave everything else as it is.

## What to deliver

1. `/app/out/cooling_loads.xlsx`, with the same sheets and layout. The program that reads it does not recalculate, so every cell
   must hold its current value.

2. `/app/out/change_note.md`, a short note on what changed. Write it however you like, but include these two lines:

   `Design load: <value> kW`

   `Units installed: <number>`

Finish with a short message saying what you delivered.
