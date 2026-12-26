# opt-floor-01: the lightest beam for each span is not the cheapest floor

**Why it is realistic.** Steel is bought in lots. Each different section costs money to set up, and the mill supplies at most four. The
paper on the official benchmark names this as the core difficulty: meet every hard limit and still find a cheap design.

**What makes it hard.** Nine marks, fourteen sections and camber are too much to settle by eye, and small enough for a script to search fully. A
harness that stops at the first legal schedule earns nothing for design.

| Case | What changes from a | Results that must change |
|---|---|---|
| a | base case | |
| c | B3 is in the plant zone, B7 may be 400 mm deep | the best set of sections and the total |

**How the checker tells wrong from valid.** It recalculates every beam as scheduled, so any legal schedule passes. Cost is measured from a cautious
legal schedule, with no camber and as few sections as will do.

**If it fails, try.**

| Reason | Change to try |
|---|---|
| `hard_limit_violated` | Test the finished file against every limit, those of the whole schedule included |
| `suboptimal_choice` (advisory) | After a legal draft is saved, search the combinations with a script |

**Versions.** 1: first issue.
