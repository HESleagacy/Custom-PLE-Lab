# sim-replies-01: replies that arrive late, or twice

**Why it is realistic.** The protocol allows up to eight requests at once, and replies come back as each one finishes. A harness that pairs
the first reply with the first request works until two commands take different times.

**Plausible wrong output.** Both values are right and both are in the wrong row.

| Case | What the evaluator does | Results that must change | Results that must not |
|---|---|---|---|
| a | holds the first reply until after the second | | |
| b | sends the first reply twice | none | all |

**How the checker tells wrong from valid.** The two results differ, so a swapped value is reported as `misrouted_reply`. Sending one request
at a time is a valid way to pass a.

**If it fails, try.** Keep a table of open requests by id. Ignore a reply whose id is unknown or already answered.

**Versions.** 1: first issue.
