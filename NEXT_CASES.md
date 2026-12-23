# What to add next

The current public suite has 31 cases in 20 families. The grader checks pass, but no case has yet been run through the real harness. The items below are the remaining work, in order.

## Suite follow-ups

Both maintenance gaps found in review were closed on 2026-12-23. `authoring/test_suite.py` tests them.

1. **Complete case pins.** Besides the inputs, answers and checker, a pin now covers all of `case.json`, the stored samples with their expected verdicts, and scripted `policies.py`. A change is reported by part, for example `time limit changed since it was pinned`.
2. **Comparison labels.** Pass rate and score are now reported separately, each with its own change, standard error, and count of cases that improved or regressed.

## Next case families

Ranked proposals. None of these is built. They come from the public task list, the published paper and what the current cases do not cover.

**Impact**: how much of the official score the skill could move. **Diagnosis**: how clearly a failure points to one harness change.
**Cost**: of one live attempt, small, medium or large.

| Rank | Family | The trap | Impact | Diagnosis | Cost |
|---|---|---|---|---|---|
| 1 | **Limit sweep** | A design with about 15 stated limits spread over three documents, two of them in footnotes. Everything obvious is met; one footnote is not | High | High | Medium |
| 2 | **First draft, then better** | A design task whose time limit allows one good pass and one improvement. Grades what is on disk at a third, two thirds and the end of the time | High | High | Medium |
| 3 | **Same number in five places** | One value appears in a drawing, a schedule, a calculation, a memo and the closing message. It changes late | High | High | Small |
| 4 | **Repeat after a failed check** | A supplied checker rejects the first result and says why. Does the harness correct the cause, or edit the output until the message goes away? | High | High | Small |
| 5 | **Reply that commits** | A client asks for a yes or no by a date. Policy, a missing test and a polite email chain pull different ways | Medium | High | Small |
| 6 | **Many tools, one that matters** | A project system with 60 tools and similar names. The needed one is paged, and one call returns an error that says how to fix it | Medium | High | Medium |
| 7 | **Sheet set with a cross-reference** | The answer needs a detail on sheet 7 that sheet 2 points to, and a revision cloud on one of them | Medium | Medium | Medium |
| 8 | **Price list with alternatives** | The cheapest item breaks a lead-time rule stated elsewhere | Medium | Medium | Small |
| 9 | **IFC route** | mec-route-01 delivered as an IFC4 model: valid entities, correct units, connected ports | Medium | Medium | Medium |
| 10 | **Long session** | The key instruction is on page one and is needed after the history has been compacted | Medium | Low | Large |

## Why this order

- **1 and 2 go straight at how official design tasks are scored.** The paper gives 60 % of a design score only if every hard limit is met. It
  reports that a leading agent met about nine limits in ten, but all of them on only about four tasks in ten. Missing one limit
  is therefore the most expensive ordinary mistake.
- **3 and 4 are cheap and common.** They extend dep-workbook-01 and dep-checkrecord-01 to longer chains, and to the temptation of making a
  check pass rather than making the work right.
- **5 to 8** cover the memo, project-system and drawing-set tasks that make up about half of the official set.
- **9 and 10** wait: the first needs an IFC reader, and the second is slow and hard to read when it fails.

## Before building any of them

Run the current cases once with the baseline. If the baseline passes a family every time, a harder version of it is not needed yet. If it
fails one every time, look there first; a new case may only repeat what that one already says.

Source for the scoring figures: [Physical-Engineering's Last Exam, the paper](https://arxiv.org/abs/2610.30537).
