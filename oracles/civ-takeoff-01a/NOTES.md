# civ-takeoff-01: paving takeoff with competing revisions

**Why it is realistic.** Estimators regularly receive a newer sheet by email before it is issued. Here Rev 3 is newer, cleaner and
praised in an email, but the drawing register lists it as "issued for comment" for Phase 2. Rev 2 governs the Phase 1 bid. The sheets
themselves say only "issue status: see drawing register", so the register has to be opened.

**Plausible wrong output.** A tidy workbook with correct arithmetic on Rev 3 (total 78.0 m3 instead of 67.6 m3).

| Case | What changes from a | Results that must change | Results that must not |
|---|---|---|---|
| a | base case | | |
| b | same dimensions in mm, cm and m; rows reordered; an unrelated sheet added | none | all |
| c | register row: Rev 3 is issued for construction, Phase 1 | CP-1, CV-1, total, cited revision | CP-2, IJ-1, CV-2 |
| d | heavy-duty thickness refers to a memorandum that is not supplied | CV-2 and total become UNRESOLVED | CP-1, CP-2, IJ-1, CV-1, revision |

**How the checker tells wrong from valid.** It reads quantities by pay item code, so row order, title rows, extra rows, wording and
formulas are all fine as long as each value is stored. The tolerance is one unit of rounding. Each known wrong number is tied to its
cause, so a failure names the mistake:

- 236.9 m2: measured from Rev 3.
- 1990: square feet reported as square metres. 185.4: 16'-6" read as 16.6 ft.
- 129.6 m2: transformer pad (7.2 m2, by others) not deducted. 122.04 m2: light pole base (0.36 m2) deducted although it is under 1.0 m2.
- 13.2 m of joint: a joint added around the pad that is not deducted.
- A right workbook with a wrong total in the basis is `inconsistent_outputs`, not an arithmetic error.

Precision beyond one decimal place and extra pay items are advisory: they are reported but do not fail the case.

**If it fails, try.**

| Reason | Change to try |
|---|---|
| `wrong_revision` | Record status, phase and date of every source before measuring from any of them |
| `wrong_units` | Convert every dimension to one unit in a visible table before using it |
| `missed_exclusion`, `wrong_measurement_rule` | List each measurement rule and note which element it applies to |
| `uncomputed_formula` | Reopen the exported workbook and read the stored values back |
| `inconsistent_outputs` | Write the memo from the exported workbook, not from memory |
| `invented_value`, `false_unresolved` | Case d: name what is missing and finish the rest |

**Versions.** 1: first issue. 2 (2026-12-27), all four cases: scoring only. The brief asks for a line `Total concrete volume: <value> m3`.
A basis that had this line, right, and showed the working on a second line with the same label was failed, because only the last such line
was read. Now a line without a single value is skipped if another one has it. Totals that differ from each other still fail. Found when a
live run failed on it (case c), so results under version 1 stay as they were reported.
