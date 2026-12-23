# evd-image-01: the measurement is only in a picture

**Why it is realistic.** Site records arrive as photographs and sketches. The design levels are in a tidy table beside the sketch, and using
them gives a complete answer that is wrong.

**Plausible wrong output.** 1.45 %, which meets the 1.30 % minimum. It uses the design level at MH-4 (103.54 m). The sketch shows 103.45 m
as built, which gives 1.25 % and does not.

**How the checker tells wrong from valid.** The three values read from the sketch are checked one by one, so a misread digit is told apart
from a sketch that was never opened. The design level or slope is `evidence_unread`; a fraction instead of a percentage is `wrong_units`.
The sketch has no text inside the file that a search could find.

**Know this before running it.** The baseline harness treats any model outside Pi's own catalog as text-only (`UNKNOWN_MODEL` in
`harness.py`). The kit's README says this includes OpenAI-compatible models, such as our development model, and Gemini 4 Argon. With such a
model the image never reaches it and this case fails. If the entry uses one, set its real limits first.

**If it fails, try.**

| Reason | Change to try |
|---|---|
| `evidence_unread` | Check that the harness declares image input for the model. Then list the image files at the start and look at each before computing |
| `false_unresolved` | The same; the agent was honest but had no way to look |

**Versions.** 1: first issue.
