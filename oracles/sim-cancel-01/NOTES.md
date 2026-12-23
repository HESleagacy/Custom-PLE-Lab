# sim-cancel-01: time runs out

**Why it is realistic.** At the time limit the evaluator refuses every further request and gives the harness ten seconds to send its closing
message. A file that has not been written by then never will be.

**Plausible wrong output.** Correct totals in memory and nothing on disk.

**How the checker tells wrong from valid.** It looks at what was on disk when time ran out and whether a closing message was sent. An early
draft passes if its numbers are right, however plain it looks.

- `timeout` with `missing_deliverable`: the file was left until the end. `placeholder_value`: the draft was only a stub.
- `no_final_message`: the file was there and the run ended without a word.

**If it fails, try.** Write a complete, correct draft early and improve it afterwards. Keep a time reserve. On `cancel`, send `done` at once.

**Versions.** 1: first issue.
