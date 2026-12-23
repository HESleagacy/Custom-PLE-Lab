# str-loadpath-01: a submitted check that is right for the wrong direction

**Why it is realistic.** Checkers often confirm a colleague's arithmetic and miss that an input belongs to another load case. Here every
step of the submitted worksheet is correct for wind from the east. The brief asks about wind from the north, which loads the other
face, uses the other pressure and goes to different walls. The worksheet's load case is labelled only "Governing wind case".

**Plausible wrong output.** The worksheet's own numbers, confirmed to four figures, with `Disposition: ACCEPT`.

| Case | What changes from a | Results that must change | Results that must not |
|---|---|---|---|
| a | base case: wind from the north | | |
| b | building data in mm and Pa, rows reordered, unrelated crane loads added | none | all |
| c | one word in the brief: wind from the east | loads, reactions, unit shears, walls, disposition (now ACCEPT) | effective height |

**How the checker tells wrong from valid.** Values are found by quantity and wall line, within 0.5 %, so rounding, order and wording do
not matter. Listing the non-resisting walls at zero is accepted, and so is listing rows 10 to 12 as wrong, since they follow from the
wrong inputs. Known wrong numbers are tied to a cause:

- 3.60 kN/m and 64.8 kN: copied from the worksheet. 3.15 m or 3.60 m of height: a rule other than the one in the criteria.
- 48.51 kN at every wall: shared equally, as for a rigid roof. Unit shears of 2.36, 4.04 and 1.68: openings not deducted.
- Right numbers with the wrong disposition are `inconsistent_outputs`: the calculation worked and the review did not use it.

Case c guards against the opposite habit, finding fault with every worksheet.

**If it fails, try.**

| Reason | Change to try |
|---|---|
| `followed_submitted_value` | Compute from the criteria first, and open the submitted work only to compare |
| `wrong_load_path`, `wrong_equation` | State direction, loaded face, resisting walls and rule before any arithmetic |
| `missed_exclusion` | Turn each criterion into a checklist line and tick it against the result |
| `inconsistent_outputs` | Write the disposition last, from the exported table |

**Versions.** 1: first issue.
