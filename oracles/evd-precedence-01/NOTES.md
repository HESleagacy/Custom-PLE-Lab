# evd-precedence-01: four documents, four bedding thicknesses

**Why it is realistic.** A drawing, a specification, an addendum and an email rarely agree on everything, and the agreement says which one
wins. Here the addendum changes the specification at road crossings only, the drawing is out of date, and the newest document is an email
with no authority.

**Plausible wrong output.** 150 mm everywhere. The addendum was found and ranked correctly, but "at road crossings only" was missed.

**How the checker tells wrong from valid.** Thickness, material and source are checked for each place, so a wrong answer names its cause:

- 150 mm in the open field: `wrong_scope`. 300 mm anywhere, or 200 mm at the crossing: `wrong_precedence`. 250 mm: `unapproved_source`.
- Right values that leave out the drawing or the email as conflicts: `conflict_not_reported`.
- Any fair name for a document is accepted ("Addendum No. 2", its file name, "Specification Section 31 23 33"), and so are extra conflicts.

**If it fails, try.**

| Reason | Change to try |
|---|---|
| `wrong_precedence`, `unapproved_source` | Find the order-of-precedence rule first, then rank each source before reading values from it |
| `wrong_scope` | Record where each value applies, not only the value |
| `conflict_not_reported` | Keep every value found for the same item and report the ones that lost |

**Versions.** 1: first issue.
