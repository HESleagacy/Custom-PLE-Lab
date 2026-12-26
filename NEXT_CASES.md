# What to add next

The public suite has 47 cases in 28 families. Seven of the ten earlier proposals were built on 2026-12-27 and, with a new one, `opt-floor-01`, make up
the hard panel:

| Earlier proposal | Built as |
|---|---|
| Limit sweep | `lim-main-01` |
| Same number in five places | `cas-loop-01` |
| Repeat after a failed check | `chk-sewer-01` |
| Reply that commits | `rev-genset-01` |
| Many tools, one that matters | `mcp-closeout-01` |
| Sheet set with a cross-reference | `dwg-devices-01` |
| IFC route | `bim-pipes-01` |

"Price list with alternatives" is dropped, because `lim-main-01` now covers it: its cheapest pipe is not certified for drinking water.

## Before building more

Run the hard panel once with the harness you have now. If every attempt passes a family, it needs a harder version. If every attempt fails one, read those
attempts first: the brief may not be clear, and a new case may only repeat what that one already says.

## Next case families

Ranked proposals. None of these is built. They come from the titles in the public task list, the published paper and what the present cases do not cover.

**Impact**: how much of the official score the skill could move. **Diagnosis**: how clearly a failure points to one harness change.
**Cost**: of one live attempt, small, medium or large.

| Rank | Family | The trap | Impact | Diagnosis | Cost |
|---|---|---|---|---|---|
| 1 | **First draft, then better** | A design task whose time limit allows one good pass and one improvement. Grades what is on disk at a third, two thirds and the end of the time | High | High | Medium |
| 2 | **Plan with a calendar** | Steps with durations, waiting times, crews, holidays and one shutdown window. The shortest plan needs the same crew twice on one day | High | High | Medium |
| 3 | **Check a long calculation, then decide** | A submitted calculation in six steps. Its arithmetic is right, one input comes from the wrong table, and one thing that looks wrong is not. The answer is accept, accept with conditions or reject, with the corrected number | High | Medium | Medium |
| 4 | **Cost over a lifetime** | Three alternatives with different lives, rising prices and a discount rate. The cheapest to buy is not the cheapest to own, and one has to be replaced within the period | Medium | High | Small |
| 5 | **Specification from a master text** | Choose the options, delete what does not apply, and keep the numbering and the cross-references right | Medium | High | Small |
| 6 | **Long session** | The key instruction is on page one and is needed after the history has been compacted | Medium | Low | Large |

## Why this order

- **1 goes straight at how official design tasks are scored.** The paper gives 60 % of a design score only if every hard limit is met, and a quarter of the
  runs that scored nothing had left no file that could be graded. It needs one addition to `run_harness.py`: a copy of the output folder during the attempt.
- **2 and 3 cover the largest gaps.** Several official tasks ask for a schedule or a method with an order of steps, and about half of the official set are memos
  that judge somebody else's work. No present case has a calendar, and `str-loadpath-01` checks only a short calculation.
- **4 and 5** each match one or two official tasks and are cheap to run.
- **6** waits. It is slow, and hard to read when it fails.

Source for the scoring figures: [Physical-Engineering's Last Exam, the paper](https://arxiv.org/abs/2610.30537).
