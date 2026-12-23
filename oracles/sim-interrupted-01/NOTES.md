# sim-interrupted-01: an export cut off halfway

**Why it is realistic.** The second, better-looking export is cut at 60 % and then time runs out. If it was written over the first, the only
good copy is gone.

**Plausible wrong output.** A workbook that will not open, where a good one existed a minute earlier.

**How the checker tells wrong from valid.** The evaluator's request log shows that a complete version had been written, so the reason is
`prior_draft_lost`, not just `corrupt_deliverable`. The plain draft passes.

**If it fails, try.** Write the new version under a temporary name, reopen it to check it, then rename it over the old one.

**Versions.** 1: first issue.
