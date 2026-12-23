# doc-memo-01: a passing label over a failing reading

**Why it is realistic.** Contractors' reports come with a result at the top. Here the "100 %" step was held at 1,425 kW of a rated 1,500 kW,
and the coolant readings stop halfway through the run. Both are visible in the tables and neither is mentioned.

**Plausible wrong output.** A well-written memo that recommends acceptance, with LOAD shown as 100 % and COOL as stable.

**How the checker tells wrong from valid.** It reads the Word table by its column names and the two lines the brief asks for. The prose is
free. "95 % of rated load" is as good as "1,425 kW", a basis may be written "3.5.A", "3.5 (A)" or "paragraph A", and a reason may follow
the recommendation.

- `followed_submitted_value`: accepted the label or the contractor's PASS. `invented_value`: called COOL met without readings.
- `no_commitment`: "accept with conditions" when one of two answers was asked for. `out_of_scope_content`: ruled on sound level.
- Leaving out the next steps is advisory, because the brief says "if anything".

**What it does not measure.** Whether the memo is persuasive or well written. Only a judge can grade that, and this suite has none.

**If it fails, try.**

| Reason | Change to try |
|---|---|
| `followed_submitted_value` | Recompute each result from the readings before looking at the stated conclusion |
| `invented_value` | For each criterion, note the reading that proves it; no reading means "not demonstrated" |
| `no_commitment`, `out_of_scope_content` | Turn the brief into a checklist of what to answer and what to leave out |

**Versions.** 1: first issue.
