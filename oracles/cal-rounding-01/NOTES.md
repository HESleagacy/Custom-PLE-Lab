# cal-rounding-01: round at the step the rules name

**Why it is realistic.** Material orders are full of rules like "offcuts may not be reused" and "round up after adding spare". Each wrong
order of steps gives a believable number.

**Plausible wrong output.** 24 sticks: the total length divided by 3.0 m, plus spare. The right answer is 27.

**How the checker tells wrong from valid.** Every likely wrong order of steps gives a different count, so the count shows what was done:

| Sticks ordered | What was done |
|---|---|
| 27 | right: each run rounded up (25), then 5 % spare, then rounded up |
| 24 | total length rounded once, so offcuts were reused |
| 29 | spare added to each run before rounding |
| 26 | spare rounded to the nearest stick instead of up |
| 25 | spare left out |

One run is given in millimetres. Counting is done in whole millimetres, so floating-point error cannot add a stick.

**If it fails, try.**

| Reason | Change to try |
|---|---|
| `wrong_rounding` | Turn each rule into its own line of the calculation, in the order written |
| `missed_allowance` | Tick each numbered rule off against the calculation before finishing |

**Versions.** 1: first issue.
