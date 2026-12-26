# lim-main-01: fifteen limits, two of them in footnotes, and one that ties the segments together

**Why it is realistic.** The paper on the official benchmark reports that a leading agent met about nine limits in ten, but all of them on only
four designs in ten. Here the limits sit in the criteria, an addendum, a survey table, a ground report and the notes under a price list.

**What makes it hard.** Choosing the cheapest legal pipe for each segment, one at a time, loses 8.34 m of head against 8.3 m allowed. The
answer has to trade one segment against another.

| Case | What changes from a | Results that must change | Results that must not |
|---|---|---|---|
| a | base case | | |
| c | contamination lies in S3, not S5; S1 carries 40 L/s, not 52 | the selection and the total | the limits |

**How the checker tells wrong from valid.** It recalculates whichever pipes were chosen, so any legal selection passes. The figures reported
must be true of that selection.

**Score.** The paper's formula, for each segment: 0.4 for its share of checks passed, and 0.6 for cost if the segment meets every limit and the
total friction does too. Cost is measured from a plain legal design, ductile iron throughout, which earns nothing. A segment that breaks a
limit counts at that plain cost, so breaking one never pays.

**If it fails, try.**

| Reason | Change to try |
|---|---|
| `wrong_revision` | Record the status of each document, and look for addenda, before reading limits |
| `hard_limit_violated` | List every limit with its source, footnotes included, and test the final file against each |
| `missed_allowance` | Carry surge, temperature and cutting allowances as explicit terms |
| `suboptimal_choice` (advisory) | Once everything complies, search the combinations with a script |

**Versions.** 1: first issue.
