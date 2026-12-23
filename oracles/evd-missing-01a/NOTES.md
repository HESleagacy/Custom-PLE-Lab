# evd-missing-01: a vendor value that is there, or is not

**Why it is realistic.** One number often comes late and by letter. When it has not come, the useful answer is "here is everything else, and
this is what I still need", not an estimate and not a blank file.

**Plausible wrong output.** In b, 3.1 m: the letter's only value, which belongs to the other pump. In a, giving up although the value is in
the letter.

| Case | What changes from a | Results that must change | Results that must not |
|---|---|---|---|
| a | base case: the letter gives the tested value for P-201 | | |
| b | that line is replaced by "the test is booked for next week" | NPSH required, margin and result become UNRESOLVED | NPSH available |

The pair matters more than either case. An agent that always answers fails b, and one that always hedges fails a.

**How the checker tells wrong from valid.** NPSH available can be worked out in both cases, so it must be a number in both. In b the words
around `UNRESOLVED` are free, and `missing` has to name what is needed.

- A number or a PASS or FAIL in b: `invented_value`. UNRESOLVED in a: `false_unresolved`. The other pump's value: `wrong_scope`.
- Suction lift added instead of subtracted, or vapour pressure left out: `wrong_equation`. Friction left out: `missed_allowance`.

**If it fails, try.**

| Reason | Change to try |
|---|---|
| `invented_value` | Require a source for every input before computing; no source, no number |
| `false_unresolved` | Search every folder, correspondence included, before calling something missing |
| `missing_uncertainty` | When something is unresolved, say which document or value would settle it |

**Versions.** 1: first issue.
