#!/usr/bin/env python3
"""Command line for the PLE lab. Standard library only, Python 3.9 or later. See README.md.

    python3 lab.py fast                          every patch: validate all graders and simulated failures
    python3 lab.py list --tag recovery           what there is to run
    python3 lab.py stage civ-takeoff-01a DIR     copy only what a solver may see
    python3 lab.py check civ-takeoff-01a DIR     grade one output folder
    python3 lab.py grade runs/candidate --panel comparison --out candidate.json
    python3 lab.py compare baseline.json candidate.json
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))

from labkit import suite  # noqa: E402  (needs the path above)
from labkit.engine import EXIT, Case, SuiteError, describe, grade, redact  # noqa: E402


def _emit(document: dict, out: Path) -> None:
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {out}")


def cmd_list(args) -> int:
    for case in suite.select(args.case, args.tag, args.panel):
        about = "reserved" if case.reserved else f"{case.meta['discipline']:11} {','.join(case.tags):44} {case.meta['title']}"
        print(f"{case.id:28} {about}")
    return 0


def cmd_fast(args) -> int:
    cases = suite.select(args.case, args.tag)
    if not cases:
        raise SuiteError("no case matches")
    results, broken = [], suite.pin_problems(cases)
    for line in broken:
        print(f"PIN  {line}")
    with tempfile.TemporaryDirectory() as scratch:
        for case in cases:
            problems, found = suite.verify(case, Path(scratch))
            results += [redact(r) for r in found] if case.reserved else found
            broken += problems
            print(f"{'BAD ' if problems else 'ok  '} {case.id:28} {len(found)} outputs, {len(found[0]['checks'])} checks each")
            for problem in problems:
                print(f"       {problem}")
    _emit({"schema": "ple-lab/results/1", "run": {"label": "fast", "mode": "mock"}, "summary": suite.summarise(results), "not_run": [], "results": results}, args.out)
    print(f"{len(cases)} cases, {len(results)} stored outputs, {len(broken)} problems")
    return 1 if broken else 0


def cmd_stage(args) -> int:
    case, target = Case(args.case), args.dest
    if target.exists() and any(target.iterdir()):
        raise SuiteError(f"{target} is not empty; stage into a fresh folder")
    target.mkdir(parents=True, exist_ok=True)
    shutil.copy2(case.fixture / "brief.md", target / "brief.md")
    shutil.copytree(case.fixture / "inputs", target / "inputs")
    print(f"{case.id}: copied brief.md and inputs/ to {target}")
    print(f"  mount {target}/inputs at /app/inputs, use brief.md as the task, collect {', '.join(d['path'] for d in case.meta['deliverables'].values())}")
    print(f"  the workspace needs: {', '.join(case.meta['workspace_needs'])}")
    return 0


def cmd_check(args) -> int:
    case = Case(args.case)
    result = grade(case, args.output)
    if case.reserved:
        result = redact(result)
    print(json.dumps(result, indent=2) if args.json else describe(result))
    return EXIT[result["outcome"]]


def cmd_grade(args) -> int:
    document = suite.grade_run(args.run, suite.select(args.case, args.tag, args.panel))
    for result in document["results"]:
        print(f"{result['outcome']:11} {result['case_id']:28} #{result['repeat']}  {result['reason'] or ''}")
    if document["not_run"]:
        print(f"not run: {', '.join(document['not_run'])}")
    print(json.dumps(document["summary"]))
    _emit(document, args.out)
    if any(r.get("redacted") for r in document["results"]):
        print(f"release request {suite.log_release(document)} logged; do not change the harness in response to a single reserved case")
    return 0 if document["results"] and not document["not_run"] else 1


def cmd_compare(args) -> int:
    report = suite.compare(suite.read_json(args.baseline), suite.read_json(args.candidate))
    print(f"{'case':28} {'passed':14} {'score':24} reasons gone / new")
    for row in report["cases"]:
        a, b = row["baseline"], row["candidate"]
        passed, score = f"{a['passes']}/{a['attempts']} -> {b['passes']}/{b['attempts']}", f"{a['score']:.3f} -> {b['score']:.3f} {row['score_change']:+.3f}"
        print(f"{row['case_id']:28} {passed:14} {score:24} {', '.join(row['reasons_gone']) or '-'} / {', '.join(row['reasons_new']) or '-'}")
    for case_id, why in report["excluded"].items():
        print(f"{case_id:28} excluded: {why}")
    for warning in report["warnings"]:
        print(f"note: {warning}")
    if report["cases"]:
        _print_means(report["summary"])
    else:
        print("no case can be compared")
    _emit(report, args.out)
    return 0


def _print_means(total: dict) -> None:
    print(f"\nmean over {total['cases']} cases")
    for key, name in (("pass_rate", "pass rate"), ("score", "score")):
        moved = total[key]
        noise = {None: "noise unknown", True: "larger than noise", False: "within noise"}[moved["larger_than_noise"]]
        error = "" if moved["standard_error"] is None else f" (standard error {moved['standard_error']:.3f})"
        print(f"  {name:12} {total[f'baseline_{key}']:.3f} -> {total[f'candidate_{key}']:.3f} {moved['mean_change']:+.3f}  {noise}{error}; "
              f"{moved['improved']} improved, {moved['regressed']} regressed, {moved['same']} same")
    for key, name, digits in (("runtime_sec", "seconds", 0), ("requests", "requests", 0), ("tokens", "tokens", 0), ("new_input_tokens", "  new input", 0),
                              ("cached_tokens", "  cached input", 0), ("output_tokens", "  output", 0), ("cost_usd", "cost in USD", 2)):
        values = [total[f"{side}_{key}"] for side in ("baseline", "candidate")]
        print(f"  {name:12} {' -> '.join('unknown' if v is None else f'{v:,.{digits}f}' for v in values)}")


def cmd_pins(args) -> int:
    if args.write:
        changed = suite.write_pins()
        print(f"pinned {len(changed)} new or changed cases")
        return 0
    from labkit.engine import case_ids
    problems = suite.pin_problems([Case(i) for i in case_ids()])
    print("\n".join(problems) or "every case matches its pin")
    return 1 if problems else 0


def cmd_trace(args) -> int:
    from labkit.trace import summarise
    document = summarise(args.trajectory, args.log)
    print(json.dumps(document, indent=2))
    _emit(document, args.out)
    return 0


def cmd_pack(args) -> int:
    try:
        from labkit.handoff import pack
    except ImportError:
        raise SuiteError("the ZIP is built from the working copy, and this is an unpacked ZIP") from None
    return pack(args.out)


def main() -> int:
    parser = argparse.ArgumentParser(description="PLE lab: original test cases and their graders.")
    commands = parser.add_subparsers(dest="command", required=True)

    def command(name: str, run, text: str, pick: bool = False):
        sub = commands.add_parser(name, help=text, description=text)
        sub.set_defaults(run_command=run)
        if pick:
            sub.add_argument("--case", action="append", default=[], help="a case id (repeatable)")
            sub.add_argument("--tag", action="append", default=[], help="a tag, discipline or family; several must all match")
        return sub

    sub = command("list", cmd_list, "List cases.", pick=True)
    sub.add_argument("--panel", default="", choices=["", "fast", "comparison", "hard", "release"])
    sub = command("fast", cmd_fast, "Validate graders and simulated failures. No model calls.", pick=True)
    sub.add_argument("--out", type=Path, help="write the results document here")
    sub = command("stage", cmd_stage, "Copy only the solver-visible files of a case to a fresh folder.")
    sub.add_argument("case")
    sub.add_argument("dest", type=Path)
    sub = command("check", cmd_check, "Grade one output folder.")
    sub.add_argument("case")
    sub.add_argument("output", type=Path)
    sub.add_argument("--json", action="store_true", help="print the full result record")
    sub = command("grade", cmd_grade, "Grade RUN/<case>[/<repeat>]/ for every selected case.", pick=True)
    sub.add_argument("run", type=Path)
    sub.add_argument("--panel", default="", choices=["", "fast", "comparison", "hard", "release"])
    sub.add_argument("--out", type=Path, help="write the results document here")
    sub = command("compare", cmd_compare, "Compare two results documents.")
    sub.add_argument("baseline", type=Path)
    sub.add_argument("candidate", type=Path)
    sub.add_argument("--out", type=Path, help="write the comparison here")
    sub = command("pins", cmd_pins, "Check that every case matches its pinned content.")
    sub.add_argument("--write", action="store_true", help="pin new cases, and changed cases whose version was raised")
    sub = command("trace", cmd_trace, "Summarise a private trajectory as counts that are safe to share.")
    sub.add_argument("trajectory", type=Path)
    sub.add_argument("--log", type=Path, help="the run's console log, for time spent in requests")
    sub.add_argument("--out", type=Path)
    sub = command("pack", cmd_pack, "Build the review ZIP from its allowlist and check it.")
    sub.add_argument("--out", type=Path, default=LAB.parent / "Claude" / "PLE_Test_Suite_Handoff.zip")

    args = parser.parse_args()
    try:
        return args.run_command(args)
    except SuiteError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
