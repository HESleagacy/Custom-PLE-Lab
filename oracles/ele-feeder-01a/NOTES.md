# ele-feeder-01: the obvious cable passes ampacity and fails voltage drop

**Why it is realistic.** Feeder sizing usually starts with ampacity. On a long run voltage drop governs instead, and a careful-looking
schedule can stop one check too early. The folder also holds a superseded edition of the cable standard with looser limits.

**Plausible wrong output.** F1 as 1 x 70 mm2: it carries 170.6 A against 150 A, but drops 3.45 % against a limit of 3.0 %. A second one
is 2 x 50 mm2, which passes both checks and costs less, but the standard does not allow parallel conductors below 70 mm2.

| Case | What changes from a | Results that must change | Results that must not |
|---|---|---|---|
| a | base case | | |
| b | lengths in km, impedances in milliohm per metre, tables reordered, unrelated circuits added | none | all |
| c | the F1 route is 150 m, not 200 m | F1 drops to 1 x 70 mm2, lowest total cost | F2, F3 and the limits |

**How the checker tells wrong from valid.** It recalculates whichever cable was chosen, so any compliant selection passes. Limits come
first; cost only affects the score. The reported length, ampacity, voltage drop and cost must be true of the chosen cable. A drop
reported as within the limit when it is not is `false_verification`. `governing_limit` accepts any limit that really rules out the next
size down, or several of them; one that does not fails. The requirement register is checked for value, clause and edition separately, so a right schedule with a wrong basis is
visible.

The score follows the form published in the PLE paper: 0.4 for the share of mandatory checks passed, plus 0.6 for cost quality only if
every mandatory check passes.

**If it fails, try.**

| Reason | Change to try |
|---|---|
| `wrong_revision` | Record the edition and status of each standard before reading limits from it |
| `hard_limit_violated` | List every binding limit, then test the final schedule against each one with a script |
| `missed_allowance` | Carry allowances into the calculation sheet as explicit terms |
| `false_verification` | Fill in reported values from the check script's output, not by hand |
| `suboptimal_choice` (advisory) | After everything complies, search the remaining options for a cheaper one |

**Versions.** 1: first issue. 2 (2026-12-27), all three cases: brief and scoring. The brief did not say what to write when two limits rule
out the next smaller conductor, which is so for F1 in case c and F2 in all, and an answer that named both was failed. The brief now says
that one is enough, and naming several true ones passes. Found when a live run failed on it (case c), so results
under version 1 stay as they were reported, and are not comparable, because the brief changed.
