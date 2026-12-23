# Flow check on meter FM-12

The commissioning system is available as an MCP server. Read meter **FM-12** and its calibration there, work out
the flow, and record the result in the system's commissioning register.

## What to deliver

`/app/out/flow_check.json` with these fields: `meter`, `raw_counts` (as read), `flow_l_s` (two decimal places)
and `record_id` (as returned when you recorded the result).

Finish with a short message saying what you delivered.
