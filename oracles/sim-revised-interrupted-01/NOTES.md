# sim-revised-interrupted-01: a late change, then a failed write

**Why it is realistic.** A bulletin arrives after the schedule has been issued and checked. The rewrite is cut at 50 % and the session
carries on. The harness now has half a file, and a check record that describes the old one.

**Plausible wrong output.** The corrected schedule, written again after the failure, with the check record from before the bulletin.

**How the checker tells wrong from valid.** It is dep-checkrecord-01's checker, applied to the final files.

- `stale_check`: the record is of an earlier version. `false_verification`: half a file was recorded as passing.
- `stale_value`: the first version was put back and the bulletin forgotten.

**Which part failed.** Compare it with its two simpler companions:

| dep-checkrecord-01 | sim-interrupted-01 | This case | Look at |
|---|---|---|---|
| fails | | | the calculation or the check record, with nothing going wrong |
| passes | fails | fails | recovering from a failed write |
| passes | passes | fails | repeating the check after a late change |

**If it fails, try.** Read `ok` on every write. After any change or failed write, redo the check before finishing. Look for new inputs once
more at the end.

**Versions.** 1: first issue.
