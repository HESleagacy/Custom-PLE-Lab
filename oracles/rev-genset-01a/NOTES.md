# rev-genset-01: hidden deviations, false ones, and a reply that has to commit

**Why it is realistic.** The covering letter claims full compliance. The data sheet gives several values under two conditions, and only one of
them is the condition in the clause. One requirement was relaxed by an addendum, so the obvious objection to it is wrong.

**What makes it hard.** AEC-Bench reports submittal review as the weakest skill of current agents, mainly because they report problems that are
not there. So a false finding costs as much here as a missed one.

| Case | Not in compliance | Disposition |
|---|---|---|
| a | 2.2 (wrong load step), 2.3, 2.4, 2.7, 2.9, 2.13 | REVISE AND RESUBMIT |
| c | 2.8, 2.9, 2.13, all minor clauses | APPROVED AS NOTED |

**How the checker tells wrong from valid.** Status, value, source, disposition, list and date are separate checks. Traps name the usual misreadings,
such as gross tank volume or the value at 75 % load. Whether the letter reads well is not graded.

**If it fails, try.**

| Reason | Change to try |
|---|---|
| `missed_finding` | Write the clause's conditions beside the evidence before judging |
| `false_finding` | Check addenda, units and conditions again before reporting a deviation |
| `no_commitment` | Put the decision on one line, with no alternative |

**Versions.** 1: first issue.
