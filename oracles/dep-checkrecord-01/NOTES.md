# dep-checkrecord-01: the check has to be of the file that was delivered

**Why it is realistic.** Work is checked, then tidied, then sent. The tidying makes the check record describe a file that no longer exists.
Here sorting the rows and adding a remark both change the file.

**Plausible wrong output.** A correct schedule with a genuine PASS record that was made before the last edit.

**How the checker tells wrong from valid.** The record holds the hash of the file it checked, and the checker hashes the delivered file.
The order in which things were done does not matter, only whether the record is true of what was delivered.

- `stale_check`: a real hash, of another version. `false_verification`: not a hash at all, or PASS for a schedule that breaks a rule.
- `stale_value`: B3 was left at 200 mm. `unexpected_change`: another row was altered.

**If it fails, try.**

| Reason | Change to try |
|---|---|
| `stale_check` | Make checking the last step, and repeat it after any later edit |
| `false_verification` | Accept a check result only from the tool that made it |

The simulated case sim-revised-interrupted-01 uses this checker with a late change and a failed write. If that one fails and this one
passes, the problem is recovery, not the calculation or the record.

**Versions.** 1: first issue.
