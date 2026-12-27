# dwg-devices-01: counting what a set of drawings shows, and only what counts

**Why it is realistic.** A take-off is one of the most common jobs done from drawings. What has to be supplied is spread over the set: a plan split over two
sheets, a typical room drawn once, a sketch issued later, and a schedule that nobody updated.

**What makes it hard.** The symbols are lines, not text, so a text extract finds almost nothing to count. Research on drawing benchmarks finds the same weak spots: AI turns drawings into text and
loses the geometry (AEC-Bench), and counts in the wrong scope or misses what is on other sheets (CivilCADBench). It also reports too many findings,
so here a false difference costs as much as a missed one.

| Case | What changes from a | Results that must change |
|---|---|---|
| a | base case: the sketch for room 103 is issued, four study rooms are typical | |
| c | other devices in every room, study 4 is drawn on the plan, and the sketch is preliminary | all counts, the schedule and the order |

**How the checker tells wrong from valid.** Each room is right or wrong as a whole, and so is each room's list of differences. An empty cell or a dash counts as zero.
Known misreadings are named: existing or deleted devices, the room outside the contract, the strip beyond the match line, only one of the two sheets, a skipped enlarged
plan, the wrong state of the sketch, and numbers copied from the schedule.

The notes on sheet E-001 state every one of these rules, so nothing is a trap. The schedule and the rules are read back from the files by `derive`. The counts exist
only as symbols. `authoring/test_checkers.py` reads the shapes in the PDF and counts them again, and the sheets were looked at.

**If it fails, try.**

| Reason | Change to try |
|---|---|
| `missed_exclusion`, `wrong_scope` | Read the notes sheet first and turn it into counting rules before looking at a plan |
| `wrong_value` in single rooms | Render each room enlarged and count twice, or read the vector shapes |
| `followed_submitted_value`, `missed_finding` | Count first, and open the schedule only to compare |
| `inconsistent_outputs` | Make the order from the delivered count file |

**Versions.** 1: first issue. 2: note 7 on sheet E-001 says that symbols are turned to suit the wall and that GFI marks a ground fault receptacle. The legend shows the duplex
upright and the GFCI lying, so in the first live round the solver told them apart by direction. That was partly our omission. Devices, counts and scoring did not change, but
scores of version 1 and 2 do not compare.
