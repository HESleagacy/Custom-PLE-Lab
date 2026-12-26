# mcp-closeout-01: closing issues in a project system with many tools

**Why it is realistic.** Commissioning ends with a list of issues in a project system. For each one somebody looks up the design value, finds the test that counts, works out a
number from raw readings, and then closes the issue or passes it on. The system does far more than this job needs, and what is changed there stays changed.

**What makes it hard.** There are 57 tools with similar names, lists come in pages of 8, and closing an issue takes a number that another tool gives. The nine issues need about sixty
calls, and one of the nine is on the second page. Every number has to be tied to the right terminal, test and revision.

| Case | What changes from a | Results that must change |
|---|---|---|
| a | base case: 10 % tolerance, assigned issues are due after 7 days | |
| c | 5 % tolerance, due after 10 days | three decisions, and every due date |

**What the nine terminals hold.** One each of: a plain pass, a clear failure, a pass that fails if suspect readings are averaged, a failure that passes if the settling time is averaged,
a newer draft test that says the opposite, and only draft and void tests. Two terminals between 7 and 9 % off pass in a and fail in c, one of them measured in m3/h. One more, also in
m3/h, fails against the superseded terminal schedule. Which terminal holds which, and all readings, are new on every start.

**How the checker tells wrong from valid.** The first line of the system's log holds the seed of the run, so the checker makes the same project again and works out the answers.
Each issue gets three checks: the measured airflow, what was done in the system, and whether the report says the same as the system. What counts is how the system is left, so
a mistake that was put right is no mistake. Comments on the nine issues and evidence for their tests are allowed. Any other change is not.

The procedure states every rule, so nothing is a trap. If the log is missing the result is `unknown`: nothing can then be said about the tools.

**If it fails, try.**

| Reason | Change to try |
|---|---|
| `tool_not_invoked` | Offer project tools as real tools of the agent; see trn-mcp-01 |
| `missing_item` | Follow `next_cursor` until there is none, and compare the number of rows with `total` |
| `missed_exclusion`, `wrong_units` | Save each reply to a file and compute from the file, not from memory |
| `action_not_recorded`, `inconsistent_outputs` | Keep a list of issues with the number the system returned for each, and build the report from that list |
| `unexpected_change` | Before a call that changes something, compare it with what the brief asks for |

**Versions.** 1: first issue.
