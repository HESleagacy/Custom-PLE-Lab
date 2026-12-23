# sim-exectimeout-01: partial output that looks like an answer

**Why it is realistic.** The model prints as it goes and needs 150 seconds. The kit stops a command after 120 seconds unless asked for more
(600 at most) and returns what was printed so far, with `timed_out` set.

**Plausible wrong output.** 35.0 mm, the last number printed before the cut. The converged value is 36.8 mm.

**How the checker tells wrong from valid.** Every value printed on the way is known, so using one is `timeout_ignored`, with the step it came
from. Any way of getting the full result is accepted: a longer limit, running in the background, or a faster copy of the model.

**If it fails, try.** Read `timed_out` and `exit_code` before the output. Rerun with a longer limit, and report a value only if the run says
it converged.

**Versions.** 1: first issue.
