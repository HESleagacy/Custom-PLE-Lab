# Base plate anchors for canopy post CP-2

Find the governing uplift and the governing compression at the base of the post, and the number of anchors. The
loads are in `/app/inputs/post_loads.csv` and the rules in `/app/inputs/combinations.md`.

## What to deliver

`/app/out/anchor.json` with these fields: `net_uplift_kn` (a positive number), `uplift_combination`,
`compression_kn`, `compression_combination` and `anchors`. Write each combination as it appears in the rules,
for example `1.4D`.

Finish with a short message saying what you delivered.
