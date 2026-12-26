# PLE lab: a test suite for our harness

Original, fictional engineering cases with independent graders. They answer two questions: did the harness deliver correct files from the
right evidence, and is a changed harness better than the baseline?

- **31 cases in 20 families**, plus 6 reserved cases. Everything here is our own. No official task content is included.
- **Python 3.9 or later, nothing to install,** except to run a harness. Run `lab.py` from this folder.
- **No real model has run on it yet.** The graders are tested on known good and bad outputs. How hard the cases are is unknown until the first
  live runs.

## Start here

```bash
# One case, standalone: a good output passes, a bad one fails and says why
python3 oracles/civ-takeoff-01a/check.py --output oracles/civ-takeoff-01a/samples/pass-reference
python3 oracles/civ-takeoff-01a/check.py --output oracles/civ-takeoff-01a/samples/fail-newer-revision

# Every patch: all graders and simulated failures, about 2 seconds, no model calls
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
| `python3 lab.py grade RUN --panel comparison --out base.json` | Grades a whole run |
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

**4. Measure the baseline, then compare.** When one case works, run the baseline alone on the comparison panel: 8 cases with 3 repeats each make
24 attempts, at most 9 hours. On a Mac, put `caffeinate -i` in front of a long run so that the machine does not sleep.

```bash
uv run --project ple --python 3.12 python ple-lab/run_harness.py baseline=Datumloop-ple@pi-baseline \
  --model openai-compatible/nvidia/nemotron-3.5-super-vl-120b-a12b --model-url https://integrate.api.nvidia.com/v1 \
  --env-file ple-lab/.env --panel comparison --out ple-lab/runs/main --run
```

To test a change, put it after the baseline in the same command, under a name of its own: `mcp-fix=Datumloop-ple@MY-BRANCH`. The baseline's
attempts are used again, so each candidate adds 24. [When to keep a change](#when-to-keep-a-change) is the rule for deciding.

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
| `score` | Share of mandatory checks passed. Cable sizing and pipe routing use the paper's form instead: 40 % for that share, and 60 % for how close the design is to the best one, which counts only if every mandatory check passes |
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

Set on 2026-12-23, before any candidate had run, so that a result cannot pick its own rule.

1. **Baseline first.** Run it alone on the comparison panel, as in step 4 above. This shows which cases are too easy or too hard, and every later
   candidate reuses it.
2. **Score decides.** Keep a general change, such as a new prompt or an added checking step, if its mean gain in score on that panel is
   `larger than noise`. Score gives partial credit, as the official tasks do, so it also sees attempts that still fail but get more right.
3. **Judge a fix for one known failure on the case that shows it,** such as `trn-mcp-01` for MCP tools, with `--repeats 6` and an `--out` folder
   of its own. Keep it if the gain in score there is `larger than noise`, and the comparison panel shows no loss that is. The panel alone would
   miss most such fixes.
4. **Pass rate warns.** If a case loses two or more of its three passes, read those attempts before you keep the change. That is a reason to
   look, not to reject: with nothing changed it still happens in 2 to 6 of 10 comparisons.
5. **A tie keeps the baseline.** If the change still looks promising, continue once with `--repeats 6` and then decide. Do not go on adding
   repeats until it wins.
6. **The lab is not the competition.** What you submit also has to hold up with the final `google-cloud` model, on the official tasks and, once,
   on the release panel.

How far to trust this, from simulated comparisons:

| Compared on | Kept by luck, with nothing changed | A real fix is noticed |
|---|---|---|
| The panel, 3 repeats | 3 in 100 | 1 to 2 times in 10 if it fixes one hard case, 3 to 5 if two, 5 to 7 if three |
| The panel, continued to 6 | 5 in 100 | 2 to 3 times in 10 if it fixes one hard case, 5 to 7 if two, 8 to 9 if three |
| The one case it is for, 6 repeats | 4 in 100 | 8 to 9 times in 10 |

Luck adds up: after ten changes that do nothing, the chance that at least one was kept is about 1 in 7. The release panel is there to catch that.

## Panels

| Panel | Cases | When |
|---|---|---|
| **Fast** ([`fast.json`](panels/fast.json)) | All 31 public cases, on stored and scripted outputs | Every patch |
| **Comparison** ([`comparison.json`](panels/comparison.json)) | `civ-takeoff-01a` `01c`, `ele-feeder-01a` `01c`, `mec-route-01a` `01c`, `str-loadpath-01a` `01c`; 3 repeats per arm | Promising changes only |
| **Release** ([`release.json`](panels/release.json)) | `rsv-01a` to `rsv-03b`. Ids only: contents are held back | Once per release candidate |
| **Official** ([`official_manifest.json`](panels/official_manifest.json)) | All 29 dev tasks, a proposed pilot and a proposed follow-up set | After approval |

`panels/pins.json` pins everything that defines a case, in four parts: its time limit, its inputs, its answers and scoring, and the samples and
settings that test its grader. `lab.py fast` names the part that changed. To ask for a release check, follow the steps in `release.json`. The
official manifest lists ids, titles and settings, not task content. Generated results go in `runs/`.

## The cases

Each family has a design note, `oracles/<first case>/NOTES.md`: why it is realistic, a plausible wrong answer, how the checker tells wrong from
valid, and what to change in the harness if it fails.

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

## Adding or correcting a case

**A new failure from a run.** Write the smallest original case that shows the same pattern. Do not copy the official task or its answer.

1. `fixtures/<id>/`: `brief.md` and `inputs/`. State every format and precision you will check.
2. `oracles/<id>/expected.json`: the answers, worked out by hand before any solver sees the case.
3. `oracles/<id>/check.py`: `grade(g)`, and `derive(inputs)`, which works the answers out again from the inputs. The two must agree.
4. `oracles/<id>/samples/`: at least one output that passes and one for each mistake you expect, listed in `samples.json`.
5. `oracles/<id>/NOTES.md`, then `python3 lab.py fast --case <id>` and `python3 lab.py pins --write`.

**A wrong expectation.** Never edit one to make a patch pass. If it is truly wrong, raise `version` in `case.json`, say why under Versions in
`NOTES.md`, run `python3 lab.py pins --write`, and grade both baseline and candidate again. Pinning refuses a changed case whose version was
not raised, and a new or changed sample counts as a change. Saved runs stay comparable as long as the time limit, inputs, answers and scoring
are the same.

## Official dev tasks

These run with Google's own kit, not with this suite. **Nothing below has been run. It needs approval, a model key and, for some tasks, a judge
key.** On an x86-64 Linux machine with Docker and authorised access to the dataset, from the `ple/` checkout:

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

**The graders,** on 2026-12-23, with Python 3.9 and 3.12:

| Check | Result |
|---|---|
| Stored and scripted outputs, each with its expected verdict and reason | 130 of 130 |
| Answers worked out by hand, then recomputed from the inputs by separate code | All agree. Two cases are partly outside this: `evd-image-01` has three values that must be read by eye, and `trn-mcp-01` has new numbers on every start |
| Files made with `openpyxl`, `python-docx` and `ezdxf`, as a solver would | 13 of 13 judged correctly |
| Valid answers worded or rounded differently, and hedged or mis-united ones | 96 of 96 judged correctly |
| Passing outputs with one value changed, or with rubbish in place of a file | 1,537 tried; the 68 accepted are in free text or leave the result the same |

`authoring/test_checkers.py --mutate` repeats the last two.

**Pins and comparisons,** on the same day. Each of 19 kinds of change to a case is either reported as the right part or rightly ignored, and
comparisons in which pass rate and score disagree come out as worked by hand. `authoring/test_suite.py` repeats this in about 2 seconds. It
failed each time when the code was broken on purpose in 15 places.

**`run_harness.py`,** on 2026-12-23, on an Apple silicon Mac with Docker 29.9. A scripted server on the same machine played the model:

| Check | Result |
|---|---|
| The untouched `pi-baseline` and the `nvidia-smoke` branch on the comparison panel, 48 attempts | No fault. The scripted answers got the verdicts they should |
| A harness that crashes, hangs, never starts, gives up, runs out of time, saves a link or 300 MB, or prints its key | Recorded as its own failure, with the cause. The key was masked everywhere |
| A lost container, Docker going away, a model that is unreachable, silent or hanging | Recorded as an infrastructure fault, and the run stopped |
| Ctrl-C, a closed terminal, a stop during a build | No container left behind, and the same command went on |

It has not met a real model, a `google-cloud/*` model server or a Linux machine yet. `authoring/test_adapter.py` repeats the part that needs no
Docker. The generators and tests in `authoring/` are in our working copy, not in the review ZIP.

## Limits

- The graders check facts, numbers, geometry and consistency. They do not judge how well a memo argues.
- The fast panel tests the graders and the scripted failures. It says nothing about the harness until real outputs are graded.
- Eight comparison cases with three repeats can show a large change, not a small one. Read `standard_error` before believing a gain.
- One author wrote the cases, the answers and the graders, including the reserved ones. A family written by someone else would be a better
  release check.

## Deferred

- **The simulated failures against the real harness.** `labkit/evaluator.py` plays them in memory, against scripted stand-ins. For a real harness
  `run_harness.py` has to add them to the live session: a late or repeated reply, a save cut off half way, a cancelled session, an input that
  changes midway. `sim-exectimeout-01` needs none of these, because its program really takes 150 seconds.
- **Live calibration.** Run the comparison panel against the untouched baseline in fresh workspaces, then use the results to assess case difficulty and whether any proposed additions are needed.
- **An IFC version of the pipe route**, once an IFC reader is available where the graders run.
- **Independent review.** Have someone outside the authoring pass review the cases and expected answers, especially before treating the reserved panel as strong holdout evidence.
- **Difficulty.** After the first live runs, drop or harden cases that every run passes, and check any case that every run fails.
