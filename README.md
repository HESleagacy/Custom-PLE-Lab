# PLE lab: a test suite for our harness

Original, fictional engineering cases with independent graders. They answer two questions: did the harness deliver correct files from the
right evidence, and is a changed harness better than the baseline?

- **47 cases in 28 families**, plus 14 reserved cases in 7 families. Everything here is our own. No official task content is included.
- **Python 3.9 or later, nothing to install,** except to run a harness. Run `lab.py` from this folder.
- **The hard panel is the one to improve against.** Its 16 cases are long, and each has 30 to 81 separate checks, so a better attempt scores higher
  even if both fail. The older comparison panel became too easy: in its last live round every case passed.
- **The hard panel has had one live round** (27 December 2026, one attempt per case, our harness on a free development model): 9 of 16 cases were
  perfect, average 0.73. The pipe routes and the device counts were the hardest. One attempt says little about small differences. The
  device counts have a new version since then, because the drawings did not say that symbols are turned.

## Start here

```bash
# One case, standalone: a good output passes, a bad one fails and says why
python3 oracles/civ-takeoff-01a/check.py --output oracles/civ-takeoff-01a/samples/pass-reference
python3 oracles/civ-takeoff-01a/check.py --output oracles/civ-takeoff-01a/samples/fail-newer-revision

# Every patch: all graders and simulated failures, about 3 seconds, no model calls
python3 lab.py fast
```

The case is a paving takeoff where a newer drawing has arrived but has not been issued. The second command prints:

```text
civ-takeoff-01a  FAIL  wrong_revision
  mandatory: 12/17 passed, 5 failed, 0 unknown   score 0.706
  x basis:governing-drawing: wrong_revision: expected C-102 Rev 2, got C-102 Rev 3
  x takeoff:source-revision: wrong_revision: expected 2, got ['3']
  x quantity:CP-1: wrong_revision: expected 184.877 m2, got 236.9  (geometry from C-102 Rev 3)
  ...
```

Add `--json` for the full record. [`examples/failure_report.json`](examples/failure_report.json) is one.

## Commands

| Command | What it does |
|---|---|
| `python3 lab.py list [--tag T] [--panel P]` | Lists cases. A tag, discipline or family works as `T` |
| `python3 lab.py fast [--case ID] [--tag T]` | Checks the graders against stored outputs and scripted failures |
| `python3 lab.py stage ID FOLDER` | Copies what a solver may see, and nothing else, to a fresh folder |
| `python3 lab.py check ID OUTPUT [--json]` | Grades one output folder |
| `python3 lab.py grade RUN --panel hard --out base.json` | Grades a whole run |
| `python3 lab.py compare base.json candidate.json` | Compares two graded runs |
| `python3 lab.py trace trajectory.json` | Turns a private trajectory into counts that are safe to share |
| `python3 lab.py pins [--write]` | Checks that no case has changed since it was pinned |

Exit codes: 0 pass, 1 fail, 2 wrong command or broken case, 3 infrastructure fault, 4 unknown.

## Running a harness on the cases

`run_harness.py` runs a harness through Google's kit, saves every attempt, grades it, and compares two harnesses if you give two. It needs
Docker, [`uv`](https://docs.astral.sh/uv/) and the `ple/` kit folder beside this one. Run it from the folder that holds both.

**1. Rehearse, with no model and no cost.** A scripted stand-in solves the first case and gives up on the second, so expect one `pass`, and one
`fail` with `missing_deliverable`:

```bash
uv run --project ple --python 3.12 python ple-lab/run_harness.py standin=ple-lab/adapter/standin \
  --case trn-mcp-01 --case civ-takeoff-01a --no-model --out ple-lab/runs/rehearsal --run
```

**2. Read the plan.** Without `--run`, the command only prints what it would do, what is missing, and the longest it could take:

```bash
uv run --project ple --python 3.12 python ple-lab/run_harness.py \
  baseline=Datumloop-ple@pi-baseline candidate=Datumloop-ple@MY-BRANCH \
  --model openai-compatible/nvidia/nemotron-3.5-super-vl-120b-a12b --model-url https://integrate.api.nvidia.com/v1 \
  --env-file ple-lab/.env --case civ-takeoff-01a --out ple-lab/runs/first
```

**3. Run it: the same command with `--run`.** This builds both harnesses and calls the model.

**4. Measure the present version, then compare.** When one case works, run the version you have now, alone, on the hard panel: 16 cases with 2
repeats each make 32 attempts, at most 18 hours. On a Mac, put `caffeinate -i` in front of a long run so that the machine does not sleep.

```bash
uv run --project ple --python 3.12 python ple-lab/run_harness.py now=Harness-PLE@COMMIT \
  --model openai-compatible/nvidia/nemotron-3.5-super-vl-120b-a12b --model-url https://integrate.api.nvidia.com/v1 \
  --env-file ple-lab/.env --panel hard --out ple-lab/runs/hard --run
```

To test a change, put it second in the same command, under a name of its own: `mcp-fix=Harness-PLE@MY-BRANCH`. The attempts of the first are
used again, so each candidate adds 32. [When to keep a change](#when-to-keep-a-change) is the rule for deciding.

- **A harness** is `NAME=REPOSITORY@COMMIT`, where a branch name works too, or `NAME=FOLDER`. A commit is copied out and the repository is
  only read, so `pi-baseline` stays untouched. With two, the first is the baseline.
- **`--model` and `--model-url`** put both harnesses on one model, in the copies only. Without them each uses its own, and two different
  models are refused. For a server on this machine add `--model-base-url http://localhost:PORT/v1`.
- **The key** is `MODEL_API_KEY`, from the environment or `--env-file`. For an NVIDIA address, `NVIDIA_API_KEY` works too. For
  `google-cloud/*` models set `MODEL_PROXY_URL` and `MODEL_PROXY_KEY`, as for the kit. Keys are masked in everything that is saved.
- **To measure noise,** give the same commit twice: `a=Datumloop-ple@pi-baseline b=Datumloop-ple@pi-baseline`.
- **To go on after a stop,** run the same command again. Finished attempts are kept, and only missing ones are run. A changed model or case
  needs a new `--out` folder, and a changed harness another name, so that no result ever mixes two versions.
- **A harness that crashes, never starts or runs out of time** has failed, and the line under the attempt says which.
- **An infrastructure fault** (Docker, the network, or a model that never answers) is recorded and not scored, and the same command tries that
  attempt again. Two in a row, or a silent model, stop the run.
- **If the model answered at first and then failed or stalled,** the script cannot tell whose fault it was, and scores the attempt. Signs are
  `model errors` in the output, or an attempt that used all its time on few requests. Read its `logs/console.txt`. If the endpoint was at
  fault, set `infrastructure_error` to `true` in its `run.json` and run the same command again.
- **Runs are private.** They hold every request the harness made. `runs/` is ignored by Git, and an `--out` folder that Git could commit is refused.
- **Compare times only within one machine.** The kit's images are x86-64, so Apple silicon runs the harness under emulation.
- **`sim-*` cases are left out.** They test how a harness reacts to faults in the evaluator, and still run only against scripted stand-ins.

Each attempt gets a new harness container, whose only way out is the kit's proxy to the model, and a new task container with no network that
holds a copy of the case's inputs. Nothing from this folder is mounted into either. The result:

```text
ple-lab/runs/first/
  candidate/                    laid out like baseline/, with comparison.json beside its results.json
  baseline/
    run.json                    model, commit, limits, kit version
    results.json                every attempt, graded
    civ-takeoff-01a/1/          one folder per attempt
      files/app/...             what the harness left under /app
      final_message.md          its closing message
      run.json                  status, seconds, requests, tokens, faults, and the time limit and inputs it had
      trace.json                counts from the trajectory: failed, repeated and timed-out requests
      trajectory.json, logs/    every request, and the output of the harness and the proxy. Private
```

What a run cannot know, such as cost, is `null`, never zero. `lab.py grade` and `lab.py compare` work on this layout, so you can grade again
without running the harness.

## Reading results

| Field | Meaning |
|---|---|
| `outcome` | `pass`, `fail`, `unknown` (nothing wrong found, but evidence is missing) or `infra_error` |
| `reason`, `reasons` | The first cause, then all of them. The codes are stable; `labkit/reasons.py` gives each one's meaning and a harness change to try |
| `checks` | Every requirement: expected, observed, file, and `pass`, `fail`, `unknown` or `skipped` |
| `mandatory` | Counts. An attempt passes only if every mandatory check passes |
| `advisories` | Things worth improving that do not fail the case, such as a compliant design that costs more than it needs to |
| `score` | Share of mandatory checks passed. Design cases use the paper's form instead: 40 % for that share, and 60 % for how close the design is to the best one. In `ele-feeder` and `mec-route` the 60 % count only if every mandatory check passes. The four design families of the hard panel are scored item by item, for example each pipe segment or beam mark, as the paper does. There a plain legal design earns nothing for design, so it scores 0.40 |
| `runtime_sec`, `requests`, `usage`, `cost_usd` | As recorded; `null` means unknown |

`compare` lines two runs up case by case and keeps two measures apart: the **pass rate**, which is the share of attempts that passed every
mandatory check, and the **score**. They can disagree: an attempt that still fails but gets more right raises only the score. For each measure
it counts the cases that improved, regressed or stayed the same, and gives the mean change. With repeats it adds the standard error, and
`larger_than_noise` says whether the mean change is more than twice that.

It refuses runs with different models or budgets, or graded by different versions of `labkit/`. It leaves out infrastructure faults, and cases
whose inputs, time limit, answers or scoring differ, and says whether those have to be run again or only graded again.
[`examples/comparison.json`](examples/comparison.json) shows a candidate that gains on two cases and breaks a third. Its gain in score is
larger than noise, and its gain in pass rate is not.

## When to keep a change

Set on 2026-12-23, before any candidate had run, so that a result cannot pick its own rule. Changed on 2026-12-27, before any model had run on the
hard panel: that panel decides now, because the comparison panel has become too easy to show a gain.

1. **The present version first.** Run it alone on the hard panel, as in step 4 above. This shows which cases are too easy or too hard, and every
   later candidate reuses it. Read the attempts that score below 0.2: a brief that is not clear is our fault, not the harness's.
2. **Score decides.** Keep a general change, such as a new prompt or an added checking step, if its mean gain in score on that panel is
   `larger than noise`. Score gives partial credit, as the official tasks do, so it also sees attempts that still fail but get more right.
3. **Judge a fix for one known failure on the case that shows it,** such as `trn-mcp-01` for MCP tools, with `--repeats 6` and an `--out` folder
   of its own. Keep it if the gain in score there is `larger than noise`, and the hard panel shows no loss that is. The panel alone would
   miss most such fixes.
4. **The comparison panel warns.** Run it before you keep a change. If a case there loses two or more of its three passes, read those attempts
   first. That is a reason to look, not to reject: between versions that pass only some of the time it happens in 2 to 6 of 10 comparisons with
   nothing changed.
5. **A tie keeps the present version.** If the change still looks promising, continue once with twice the repeats and then decide. Do not go on
   adding repeats until it wins.
6. **The lab is not the competition.** What you submit also has to hold up with the final `google-cloud` model, on the official tasks and, once,
   on the release panel.

How far to trust this, from simulated comparisons on the comparison panel. The hard panel has no such table yet, because its noise is known only
after the first live round:

| Compared on | Kept by luck, with nothing changed | A real fix is noticed |
|---|---|---|
| The panel, 3 repeats | 3 in 100 | 1 to 2 times in 10 if it fixes one hard case, 3 to 5 if two, 5 to 7 if three |
| The panel, continued to 6 | 5 in 100 | 2 to 3 times in 10 if it fixes one hard case, 5 to 7 if two, 8 to 9 if three |
| The one case it is for, 6 repeats | 4 in 100 | 8 to 9 times in 10 |

Luck adds up: after ten changes that do nothing, the chance that at least one was kept is about 1 in 7. The release panel is there to catch that.

## Panels

| Panel | Cases | When |
|---|---|---|
| **Fast** ([`fast.json`](panels/fast.json)) | All 47 public cases, on stored and scripted outputs | Every patch |
| **Hard** ([`hard.json`](panels/hard.json)) | The 16 cases of the eight hard families; 2 repeats per arm | Every change that may be kept |
| **Comparison** ([`comparison.json`](panels/comparison.json)) | `civ-takeoff-01a` `01c`, `ele-feeder-01a` `01c`, `mec-route-01a` `01c`, `str-loadpath-01a` `01c`; 3 repeats per arm | Before a change is kept, to see that nothing broke |
| **Release** ([`release.json`](panels/release.json)) | `rsv-01a` to `rsv-07b`. Ids only: contents are held back | Once per release candidate |
| **Official** ([`official_manifest.json`](panels/official_manifest.json)) | All 29 dev tasks, a proposed pilot and a proposed follow-up set | After approval |

`panels/pins.json` pins everything that defines a case, in four parts: its time limit, its inputs, its answers and scoring, and the samples and
settings that test its grader. `lab.py fast` names the part that changed. To ask for a release check, follow the steps in `release.json`. The
official manifest lists ids, titles and settings, not task content. Generated results go in `runs/`.

## The cases

Each family has a design note, `oracles/<first case>/NOTES.md`: why it is realistic, a plausible wrong answer, how the checker tells wrong from
valid, and what to change in the harness if it fails.

**The hard panel.** Each family has a base case **a** and a twin **c** in which some of the right answers differ.

| Case | The work | What makes it hard | Checks |
|---|---|---|---|
| **lim-main-01** | Choose the pipes of a water main | Fifteen limits in five files, two of them in footnotes and one changed by an addendum. The cheapest pipe for each segment breaks a limit on all of them together | 81 |
| **opt-floor-01** | Choose the beams of a floor | Every different section costs money, so the lightest beam for each span is not the cheapest floor | 77 |
| **chk-sewer-01** | Design a sewer that the district's program accepts | The program covers half of the rules, and its log has to belong to the delivered file | 50 |
| **cas-loop-01** | Bring a pump package up to date after a change | One change reaches a workbook, a record, a drawing and a memo. A second notice is only a draft | 36, 37 |
| **rev-genset-01** | Review a submittal and answer the contractor | The letter claims full compliance. Some deviations are hidden, and some apparent ones are not real | 37 |
| **dwg-devices-01** | Count the devices on a set of PDF drawings and order them | The symbols are lines, not text. A plan is split over two sheets, rooms repeat, and a sketch replaces one of them | 42 |
| **bim-pipes-01** | Route five services through a 3D model and deliver them as IFC | Three openings for five services, so the best way for one blocks another | 76 |
| **mcp-closeout-01** | Close, assign or retest nine issues in a project system | 57 tools with similar names, lists in pages, and changes that stay. The readings are new in every run | 30 |

**The other cases.**

| Case | Exercises | The trap |
|---|---|---|
| **civ-takeoff-01** a–d | evidence, calculation, export | A newer drawing that has not been issued; feet and inches; an exclusion. **b** same data in other units, **c** the newer drawing is issued, **d** a dimension is missing |
| **str-loadpath-01** a–c | evidence, calculation, review | A submitted check whose arithmetic is right and whose wind direction is wrong. **b** reformatted, **c** the direction it was right for |
| **ele-feeder-01** a–c | evidence, calculation, optimisation | A cable that carries the current and drops too much voltage; a superseded standard. **b** other units, **c** a shorter route |
| **mec-route-01** a–c | geometry, optimisation | A pipe that clears the tray only if its insulation is forgotten. **b** in metres, **c** the tray is higher, so the route must go under |
| evd-precedence-01 | evidence | Four documents, four thicknesses, and a rule for which one wins |
| evd-missing-01 a, b | evidence, uncertainty | A vendor value that is in a letter (**a**) or has not arrived (**b**) |
| evd-image-01 | evidence, image | The measured level exists only in a sketch |
| cal-rounding-01 | calculation | Each wrong order of rounding gives a different believable count |
| cal-envelope-01 | calculation | The governing combination is the one with less dead load |
| dep-workbook-01 | dependency, export | One changed input, five dependent values, and formulas saved without results |
| dep-checkrecord-01 | dependency, verification | A check record made before the last edit |
| dlv-package-01 | delivery, dependency | Four files in an archive that must change together |
| doc-memo-01 | evidence, document | A "100 %" label over a reading of 95 %, in a Word memo |
| trn-longlog-01 | tools, evidence | The answer is in the part of a long log that a cut reply leaves out |
| trn-mcp-01 | tools | Listing a tool is not calling it, and calling it is not using its value |
| sim-replies-01 a, b | tools, simulated | Replies out of order (**a**) or repeated (**b**) |
| sim-exectimeout-01 | tools, recovery, simulated | Partial output from a stopped command looks like an answer |
| sim-cancel-01 | recovery, simulated | Time runs out before the file is saved |
| sim-interrupted-01 | recovery, export, simulated | A cut-off export destroys the only good copy |
| sim-revised-interrupted-01 | dependency, recovery, simulated | A late change, a failed write, and a check record that is now stale |

Variants are kept in the same panel as their base case. [`NEXT_CASES.md`](NEXT_CASES.md) ranks what to add next.

### Why the hard cases look the way they do

| What research on such benchmarks found | What we do |
|---|---|
| The best agent met 91 % of the limits, but all of them on only 41 % of the designs. A design no better than a plain legal one earns no credit ([PLE](https://arxiv.org/abs/2610.30537)) | Many limits at once, some for the whole design. A plain legal design scores 0.40 |
| Difficulty must come from the work, never from vague instructions or hidden traps ([PLE](https://arxiv.org/abs/2610.30537)) | Every rule that is graded is written in the inputs. The solver is told which documents govern |
| A trivial agent that returned nothing passed 38 % of one benchmark's tasks ([Agentic Benchmark Checklist](https://arxiv.org/abs/2507.02825)) | Empty files score 0.03 to 0.14, and handing back the old issue at most 0.22 |
| Agents reviewing submittals report problems that are not there; the best one scored 23 of 100 ([AEC-Bench](https://arxiv.org/abs/2603.29199)) | A false finding costs as much as a missed one |
| After a change, 18 to 34 % of the values that had to change stayed as they were ([CivilCADBench](https://arxiv.org/abs/2611.28853)) | Each changed value is checked in every file, and leaving the rest alone counts only if something was brought up to date |
| No model solved more than 3.4 % of the tasks of changing a 3D model to a strict standard ([BIM-Edit](https://arxiv.org/abs/2606.20146)) | The model is measured, not only opened, and every pipe run is a check of its own |
| A test for changing instructions needs notices that change nothing, too ([ClawArena](https://arxiv.org/abs/2604.04202)) | Drafts, withdrawn items and refused requests stand beside the changes that count |
| Comparing the same tasks and repeating them cuts the noise; two runs cut the variance by a third, four by half ([Error bars for evals](https://arxiv.org/abs/2411.00640)) | The same cases for both versions, at least twice |
| Tasks that 30 to 70 % of runs pass say the most about a difference ([Efficient benchmarking](https://arxiv.org/abs/2603.23749)) | After the first live round, drop or replace what always passes or always fails |

What known outputs score, to read a result by:

| Output | Score |
|---|---|
| Empty files with the right names and columns | 0.03 to 0.14 |
| The old issue handed back, or a report on work that was not done in the system | 0.22 to 0.37 |
| A design that breaks a limit all its parts share, or comes with a check record that is not true of it | 0.15 to 0.40 |
| A plain design that breaks no limit | 0.40 |
| The contractor's word or an old schedule copied instead of checked | 0.43 to 0.57 |
| One kind of mistake that runs through the work, such as one sheet of two, wrong units or a stale drawing | 0.50 to 0.90 |
| A good design in which one or two parts break a limit of their own | 0.64 to 0.93 |
| A single slip | 0.87 to 0.97 |
| Everything right and the best design known | 1.00 |

## Adding or correcting a case

**A new failure from a run.** Write the smallest original case that shows the same pattern. Do not copy the official task or its answer.

1. `fixtures/<id>/`: `brief.md` and `inputs/`. State every format and precision you will check.
2. `oracles/<id>/expected.json`: the answers, worked out by hand before any solver sees the case.
3. `oracles/<id>/check.py`: `grade(g)`, and `derive(inputs)`, which works the answers out again from the inputs. The two must agree. For a design case,
   `share_quality` in `labkit/shared.py` scores each part of the design as the paper does.
4. `oracles/<id>/samples/`: at least one output that passes and one for each mistake you expect, listed in `samples.json`.
5. `oracles/<id>/NOTES.md`, then `python3 lab.py fast --case <id>` and `python3 lab.py pins --write`.

**A wrong expectation.** Never edit one to make a patch pass. If it is truly wrong, raise `version` in `case.json`, say why under Versions in
`NOTES.md`, run `python3 lab.py pins --write`, and grade both baseline and candidate again. Pinning refuses a changed case whose version was
not raised, and a new or changed sample counts as a change. Saved runs stay comparable as long as the time limit, inputs, answers and scoring
are the same.

## Official dev tasks

These run with Google's own kit, not with this suite. **None of them has been scored yet. A run needs approval, a model key and, for some tasks, a
judge key.** On an x86-64 Linux machine with Docker and authorised access to the dataset, from the `ple/` checkout:

```bash
# Pilot: one task, automated checks only
uv run python eval/run.py ENTRY --env-file local.env --tasks wind-diaphragm-shear --trials 1 --no-export --out OUT/pilot-1

# Follow-up: all four disciplines and all three grading modes
uv run python eval/run.py ENTRY --env-file local.env --trials 1 --no-export --out OUT/followup-baseline-1 \
  --tasks wind-diaphragm-shear,cooling-water-flush-plan,lv-cable-sizing,fire-test-validation-memo,engineers-estimate-check
```

- `--no-export` keeps experiments out of the entry's `artifacts/` folder. The runner has no repeat option: run it again with a new `--out`.
- **The runner fetches the dataset's latest commit every time.** It does not use the revision recorded in the kit. Before comparing two runs,
  check that `tasks_revision` is the same in both `results.json` files. To fix it, give both runs one clean checkout with
  `--tasks-dir CHECKOUT/tasks` and write its commit down, because the runner then records only the folder.
- **Official tasks are gated data.** Before sending them to a model endpoint, confirm that the dataset's terms and the endpoint's terms allow it.
- Use `--trials 1` for both arms. The kit warns that timed graders score lower when tasks compete for processors.
- Why these tasks, what they need and how far their results can be trusted is in `panels/official_manifest.json`.

## How this was checked

**The graders,** on 2026-12-27, with Python 3.9 and 3.12:

| Check | Result |
|---|---|
| Stored and scripted outputs, each with its expected verdict and reason | 215 of 215 |
| Answers worked out first, then recomputed from the inputs by separate code | All agree. Partly outside this are `evd-image-01`, with three values that must be read by eye, and `trn-mcp-01` and `mcp-closeout-01`, whose readings are new on every start |
| Devices of `dwg-devices-01` counted again from the shapes in the PDF | 151 and 145, as in the answers |
| Files of the hard and the newest reserved cases made again with `openpyxl`, `python-docx`, `ezdxf` and `ifcopenshell`, as a solver would | 116 of 116 judged correctly |
| Valid answers worded or rounded differently, and hedged or mis-united ones | 159 of 159 judged correctly |
| Passing outputs with one value changed, or with rubbish in place of a file | 4,204 tried; the 103 accepted are in free text or leave the result the same |

`authoring/test_checkers.py --mutate` repeats all but the first two and the libraries, in about a minute. `lab.py fast` does the first two.

**Pins, scores and comparisons.** Each of 19 kinds of change to a case is either reported as the right part or rightly ignored. Design scores, and
comparisons in which pass rate and score disagree, come out as worked by hand. `authoring/test_suite.py` repeats this in about 2 seconds. It
failed each time when the code was broken on purpose in 36 places.

**`run_harness.py`,** on 2026-12-23, on an Apple silicon Mac with Docker 29.9. A scripted server on the same machine played the model:

| Check | Result |
|---|---|
| The untouched `pi-baseline` and the `nvidia-smoke` branch on the comparison panel, 48 attempts | No fault. The scripted answers got the verdicts they should |
| A harness that crashes, hangs, never starts, gives up, runs out of time, saves a link or 300 MB, or prints its key | Recorded as its own failure, with the cause. The key was masked everywhere |
| A lost container, Docker going away, a model that is unreachable, silent or hanging | Recorded as an infrastructure fault, and the run stopped |
| Ctrl-C, a closed terminal, a stop during a build | No container left behind, and the same command went on |

Since 2026-12-26 it has also run the comparison panel with a real model, on GitHub's Linux machines. It has not met a `google-cloud/*` model server
yet.

On 2026-12-27 the solver's container got tools for PDF, DXF and IFC files. On the same Mac, each of them opened the cases' own files in it, with no
network. Then two scripted harnesses did the whole hard panel in it, 32 attempts without a fault. The one that hands in the reference answers passed all
16 cases, also the one in which it has to work through the project system. The one that hands in known wrong answers failed all 16, each for the
expected reason.

`authoring/test_adapter.py` repeats the part that needs no Docker. The generators and tests in `authoring/` are in our working copy, not in the review ZIP.

## Limits

- The graders check facts, numbers, geometry and consistency. They do not judge how well a memo argues.
- The fast panel tests the graders and the scripted failures. It says nothing about the harness until real outputs are graded.
- Eight cases with three repeats, or sixteen with two, can show a large change, not a small one. Read `standard_error` before believing a gain.
- One author wrote the cases, the answers and the graders, including the reserved ones, and also works on the harness. A family written by someone
  else would be a better release check.

## Deferred

- **The simulated failures against the real harness.** `labkit/evaluator.py` plays them in memory, against scripted stand-ins. For a real harness
  `run_harness.py` has to add them to the live session: a late or repeated reply, a save cut off half way, a cancelled session, an input that
  changes midway. `sim-exectimeout-01` needs none of these, because its program really takes 150 seconds.
- **Live calibration.** Run the hard panel once with the present harness. Then drop or replace the cases that every attempt passes or every attempt
  fails, and correct any brief that turns out not to be clear.
- **Independent review.** Have someone outside the authoring pass review the cases and expected answers, especially before treating the reserved panel as strong holdout evidence.
- **An easier or harder version of a hard case,** if the first live round shows that most of them score alike.
