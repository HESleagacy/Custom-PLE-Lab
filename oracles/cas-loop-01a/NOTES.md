# cas-loop-01: one issued change that has to reach five places

**Why it is realistic.** A late change touches three inputs. From there it runs through flow, pipe, head, motor, breaker, header, volume and
vessel, and each of those is written in a workbook, a JSON record, a drawing and a memo. A second notice in the same folder is only a draft.

**What makes it hard.** Every number is easy. The work is carrying all of them through all files, and leaving the rest alone. CivilCADBench
reports the same weakness as its "stale rate", the share of values that should have changed and did not.

| Case | What changes from a | Results that must change |
|---|---|---|
| a | base case: Z3 +118 kW, Z5 to 8 K, Z2 +35 m | |
| c | Z3 +14 kW, Z5 to 10 K, Z2 +90 m | other zones change size, and some totals stay as they were |

**How the checker tells wrong from valid.** Each changed zone and each total is one check per file. All unaffected zones together are one check,
so leaving them alone earns little. The memo must list what changed and nothing else.

**If it fails, try.**

| Reason | Change to try |
|---|---|
| `stale_value` | Generate every file from one record, then compare each file with it after saving |
| `unapproved_source` | Record the status of every notice before using it |
| `unexpected_change` | Compare the new files with the old ones, and explain every difference |
| `missing_item`, `false_finding` | Build the memo's table from that comparison, not from memory |

**Versions.** 1: first issue.
