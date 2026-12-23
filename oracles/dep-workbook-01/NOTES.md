# dep-workbook-01: one input changes, five results follow

**Why it is realistic.** A change notice alters one cell. The room load, two totals, the unit count and the covering note all depend on it.
The workbook uses formulas, and the most common Python library for editing workbooks drops their stored results when it saves.

**Plausible wrong output.** The right formulas and an empty-looking workbook: the change was made with `openpyxl`, so any program that does
not recalculate sees no values. Next most likely: the workbook is right and the note still says 282.785 kW.

**How the checker tells wrong from valid.** It reads the values stored in the file, as a grader or a downstream program would. A formula
with its stored result and a plain number are both accepted; replacing formulas with numbers is advisory. The rest of the workbook is
compared with the original, cell by cell.

- `uncomputed_formula`: a formula with no stored value. `stale_value`: a value from before the change.
- `inconsistent_outputs`: the workbook is right and the note is not. `unexpected_change`: something the notice did not mention was altered.

**If it fails, try.**

| Reason | Change to try |
|---|---|
| `uncomputed_formula` | After saving, recalculate (for example with LibreOffice) and reopen the file to read the values back |
| `stale_value` | List what depends on the changed cell before editing |
| `inconsistent_outputs` | Write the note from the exported workbook |
| `unexpected_change` | Edit the original file in place, then compare it with the original |

**Versions.** 1: first issue.
