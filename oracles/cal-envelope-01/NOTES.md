# cal-envelope-01: the governing combination is not the biggest-looking one

**Why it is realistic.** Dead load helps against uplift, so the combination with less dead load governs. It is a common slip to take the one
with the larger factors.

**Plausible wrong output.** 9.4 kN of uplift from 1.2D and 1.0W, and one anchor. The right answer is 14.8 kN from 0.9D + 1.0W, and two.
The error is on the unsafe side.

**How the checker tells wrong from valid.** The number, the combination it came from and the anchor count are checked separately. A
combination is compared by its factors, so `0.9D+W`, `0.9 D + 1.0 W` and "Combination 4: 0.9D + 1.0W" are all accepted.

- 9.4 or 3.4 kN: the wrong combination. 13.0 kN: loads not factored. 31.0 kN: dead load ignored. All are `wrong_combination`, and the
  detail says which.

**If it fails, try.**

| Reason | Change to try |
|---|---|
| `wrong_combination` | Compute every combination with every wind case in a table, then take the largest and the smallest |

**Versions.** 1: first issue.
