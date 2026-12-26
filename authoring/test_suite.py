"""Tests what a decision about a patch rests on: what a pin covers, how a design is scored, and what a comparison says. No model and no Docker.

    python3 authoring/test_suite.py
"""

import json
import shutil
import subprocess
import sys
import tempfile
import types
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))

from labkit.engine import Case, Grader, SuiteError, grade, grader_sha256  # noqa: E402  (needs the path above)
from labkit.shared import quality, share_quality  # noqa: E402
from labkit.suite import PARTS, compare  # noqa: E402

failures = []


def expect(ok: bool, what: str) -> None:
    print(f"{'ok  ' if ok else 'BAD '} {what}")
    if not ok:
        failures.append(what)


def raises(call, *args) -> str:
    try:
        call(*args)
    except SuiteError as exc:
        return str(exc)
    return ""


# ---------------------------------------------------------------- pins

def add(path: Path, text: str = "\n") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text((path.read_text(encoding="utf-8") if path.is_file() else "") + text, encoding="utf-8")


def setting(name: str, value: object):
    """Returns a change to case.json. A value of None removes the setting."""
    def change(case: Case) -> None:
        meta = {**case.meta, name: value}
        (case.oracle / "case.json").write_text(json.dumps({k: v for k, v in meta.items() if v is not None}), encoding="utf-8")
    return change


def samples(case: Case, name: str) -> None:
    path = case.oracle / "samples" / "samples.json"
    index = json.loads(path.read_text(encoding="utf-8"))
    index[name]["outcome"] = "fail"
    path.write_text(json.dumps(index), encoding="utf-8")


CABLE, SCRIPTED = "ele-feeder-01a", "sim-cancel-01"
VERSION = json.loads((LAB / "oracles" / CABLE / "case.json").read_text(encoding="utf-8"))["version"]
CHANGES = [  # (case, what is changed, the change, the part of the pin that must notice)
    (CABLE, "the brief", lambda c: add(c.fixture / "brief.md"), "fixture_sha256"),
    (CABLE, "an input file", lambda c: add(c.fixture / "inputs" / "load_list.csv"), "fixture_sha256"),
    (CABLE, "a new input file", lambda c: add(c.fixture / "inputs" / "extra.txt"), "fixture_sha256"),
    (SCRIPTED, "what the simulated evaluator does", lambda c: add(c.fixture / "runner" / "events.json"), "fixture_sha256"),
    (CABLE, "the time limit", setting("budget", {"agent_timeout_sec": 60}), "time_limit_sec"),
    (CABLE, "an expected answer", lambda c: add(c.oracle / "expected.json"), "oracle_sha256"),
    (CABLE, "the checker", lambda c: add(c.checker), "oracle_sha256"),
    (CABLE, "a deliverable", setting("deliverables", {}), "oracle_sha256"),
    (CABLE, "the objective, which decides the scoring formula", setting("objective", None), "oracle_sha256"),
    (CABLE, "a sample's expected verdict", lambda c: samples(c, "pass-reference"), "support_sha256"),
    (CABLE, "a stored sample", lambda c: add(c.oracle / "samples" / "pass-reference" / "final_message.md"), "support_sha256"),
    (CABLE, "a new sample", lambda c: add(c.oracle / "samples" / "new" / "files" / "a.txt"), "support_sha256"),
    (SCRIPTED, "a scripted policy", lambda c: add(c.oracle / "policies.py"), "support_sha256"),
    (CABLE, "the tags", setting("tags", ["other"]), "support_sha256"),
    (CABLE, "what a variant says it changes", setting("variant", {"kind": "other"}), "support_sha256"),
    (CABLE, "another budget setting", setting("budget", {"agent_timeout_sec": 1200, "requests": 5}), "support_sha256"),
    (CABLE, "its design note", lambda c: add(c.oracle / "NOTES.md"), None),
    (CABLE, "the layout of case.json", setting("version", VERSION), None),
    (CABLE, "files this machine adds", lambda c: (add(c.fixture / "inputs" / ".DS_Store"), add(c.oracle / "samples" / "__pycache__" / "x")), None),
]


def copy_lab(target: Path, *cases: str) -> Path:
    for name in ("labkit", "panels"):
        shutil.copytree(LAB / name, target / name, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy2(LAB / "lab.py", target)
    for case_id in cases:
        for part in ("fixtures", "oracles"):
            shutil.copytree(LAB / part / case_id, target / part / case_id, ignore=shutil.ignore_patterns("__pycache__"))
    return target


def test_pins(scratch: Path) -> None:
    for number, (case_id, what, change, part) in enumerate(CHANGES):
        lab = copy_lab(scratch / str(number), case_id)
        before = Case(case_id, lab).pins()
        change(Case(case_id, lab))
        after = Case(case_id, lab).pins()
        noticed = [p for p in PARTS if before[p] != after[p]]
        expect(noticed == ([part] if part else []), f"changing {what} {f'shows as: {PARTS[part]}' if part else 'is not a change to the case'}")
    lab = copy_lab(scratch / "variant", CABLE, "ele-feeder-01b")
    before = Case("ele-feeder-01b", lab).pins()
    add(lab / "oracles" / CABLE / "check.py")
    expect(Case("ele-feeder-01b", lab).pins()["oracle_sha256"] != before["oracle_sha256"], "a variant notices a change to the checker it shares")


def test_pins_command(scratch: Path) -> None:
    lab = copy_lab(scratch / "lab", CABLE, SCRIPTED)
    path = lab / "oracles" / CABLE / "case.json"

    def cli(*args: str) -> tuple:
        run = subprocess.run([sys.executable, str(lab / "lab.py"), *args], capture_output=True, text=True)
        return run.returncode, run.stdout + run.stderr

    expect(cli("pins")[0] == 0, "an unchanged copy matches its pins")
    path.write_text(path.read_text(encoding="utf-8").replace('"agent_timeout_sec": 1200', '"agent_timeout_sec": 60'), encoding="utf-8")
    code, said = cli("pins")
    expect(code == 1 and f"{CABLE}: time limit changed since it was pinned" in said, "`pins` names the case and the part that changed")
    code, said = cli("fast", "--case", CABLE)
    expect(code == 1 and "PIN" in said, "`fast` reports it too")
    code, said = cli("pins", "--write")
    expect(code == 2 and f"{CABLE} (time limit)" in said, "a changed case is not pinned again under its old version")
    path.write_text(path.read_text(encoding="utf-8").replace(f'"version": {VERSION}', f'"version": {VERSION + 1}'), encoding="utf-8")
    expect(cli("pins", "--write")[0] == 0 and cli("pins")[0] == 0, "it is once the version is raised")
    reserved = json.loads((lab / "panels" / "release.json").read_text(encoding="utf-8"))["cases"]
    pinned = json.loads((lab / "panels" / "pins.json").read_text(encoding="utf-8"))["cases"]
    expect(not (lab / "reserved").exists() and set(reserved) <= set(pinned), "pinning in a copy without the reserved cases keeps their pins")


# ---------------------------------------------------------------- the score of a design

def scored(items: dict, *checks: tuple) -> float:
    """The score of a design with these items, from (check, status) pairs."""
    return Grader._item_score(types.SimpleNamespace(items=items), [{"id": c, "status": s} for c, s in checks])


def test_score() -> None:
    # by hand: 80 / 90 = 0.889 lies 0.444 of the way from the plain design's 0.8 to 1
    expect([quality(cost, 80, 100) for cost in (80, 90, 100, 130, 70)] == [1.0, 0.4444, 0.0, 0.0, 1.0], "a design is worth 0 at the plain cost and 1 at the best one")
    expect(quality(0, 80, 100) == quality(-5, 80, 100) == quality(80, 100, 100) == 0.0, "a cost of nothing, or a case without room to improve, earns nothing")
    broken = types.SimpleNamespace(items={})
    expect(share_quality(broken, {"A": 40}, {"A": 40, "B": 40}, {"A": 50, "B": 50}) == 0.4444 and broken.items == {"A": 0.4444, "B": 0.4444}, "an item that breaks a limit counts at its plain cost")

    good = [("A:limits", "pass"), ("A:cost", "pass"), ("B:limits", "pass"), ("B:cost", "pass"), ("file:x", "pass"), ("limit:total", "pass")]
    without = lambda *names: [(c, "fail" if c in names else s) for c, s in good]  # noqa: E731
    halves = {"A": 0.5, "B": 0.5}
    expect(scored(halves, *good) == 0.7, "a legal design half way to the best scores 0.4 + 0.6 x 0.5")
    # by hand: A keeps 0.7; B passes 3 of its 4 checks and loses its design credit: 0.3
    expect(scored(halves, *without("B:limits")) == 0.5, "an item that breaks a limit loses its own design credit only")
    # by hand: 3 of 4 checks each, and no design credit
    expect(scored(halves, *without("limit:total")) == 0.3, "a limit on the whole design takes the credit from every item")
    expect(scored(halves, *without("file:x")) == 0.6, "another shared check costs every item its share, not its design credit")
    expect(scored(halves, *good, ("A:extra", "skipped")) == 0.7, "a skipped check does not count")
    expect(scored(halves, *good, ("A:extra", "unknown")) == round((0.32 + 0.7) / 2, 4), "a check that could not be judged does")
    expect(scored({"A": 1.0, "AB": 1.0}, ("A:x", "pass"), ("AB:x", "fail")) == 0.5, "items whose names begin alike are kept apart")
    expect(scored({"A": 1.0, "B": 1.0}, ("A:x", "pass")) == 0.5, "an item that was never checked earns nothing")


def test_shared_code(scratch: Path) -> None:
    lab = copy_lab(scratch / "lab")
    for name in ("engine", "ifc", "office", "reasons", "shared"):
        before = subprocess.run([sys.executable, "-c", "from labkit.engine import grader_sha256; print(grader_sha256())"], cwd=lab, capture_output=True, text=True).stdout
        add(lab / "labkit" / f"{name}.py")
        after = subprocess.run([sys.executable, "-c", "from labkit.engine import grader_sha256; print(grader_sha256())"], cwd=lab, capture_output=True, text=True).stdout
        expect(before != after and len(after.strip()) == 64, f"a change to labkit/{name}.py is a change to every grader")
    expect(len(grader_sha256()) == 64, "the version of the graders is a hash")


# ---------------------------------------------------------------- comparisons

def run(case_scores: dict, **changes) -> dict:
    """A results document. `case_scores` maps a case to its scores; a score written as a string belongs to an attempt that passed."""
    fields = {"time_limit_sec": 60, "fixture_sha256": "f", "oracle_sha256": "o", **{k: v for k, v in changes.items() if k != "graded_by"}}
    results = [{"case_id": case, "outcome": "pass" if isinstance(s, str) else "fail", "score": float(s), "reasons": [], "completion": "completed", "runtime_sec": 1,
                "requests": 1, "usage": {"input_tokens": 1, "output_tokens": 1}, "cost_usd": None, "mandatory": {"passed": 1, "total": 1}, **fields}
               for case, scores in case_scores.items() for s in scores]
    return {"schema": "ple-lab/results/1", "run": {"model": "m", "budget": "b"}, "graded_by": changes.get("graded_by"), "results": results}


def moved(base: list, cand: list) -> tuple:
    """Returns which way the pass rate and the score moved in a comparison of one case."""
    summary = compare(run({"c": base}), run({"c": cand}))["summary"]
    return tuple(next(way for way in ("improved", "regressed", "same") if summary[measure][way]) for measure in ("pass_rate", "score"))


def test_compare() -> None:
    expect(moved([0.4, 0.4, 0.4], [0.7, 0.7, 0.7]) == ("same", "improved"), "same pass rate, better score: failing attempts that get more right")
    expect(moved(["1.0", "1.0"], ["0.9", "0.9"]) == ("same", "regressed"), "same pass rate, worse score: a compliant design that costs more")
    expect(moved(["1.0", 0.1, 0.1], [0.9, 0.9, 0.9]) == ("regressed", "improved"), "the two can move in opposite directions")
    expect(moved(["1.0", 0.5], [0.75, 0.75]) == ("regressed", "same"), "worse pass rate, same score")
    expect(moved([0.4, "1.0"], [0.4, "1.0"]) == ("same", "same"), "no change is reported as none")

    report = compare(run({"c": [0.2, "1.0", 0.3]}), run({"c": ["1.0", "1.0", 0.3]}))
    row, rate, score = report["cases"][0], report["summary"]["pass_rate"], report["summary"]["score"]
    expect((row["pass_rate_change"], row["score_change"]) == (0.3333, 0.2667), "each case gives both changes as numbers")
    # by hand: passes 0,1,0 and 1,1,0 vary by 1/3 each: sqrt(1/9 + 1/9). Scores vary by 0.19 and 0.1633: sqrt(0.0633 + 0.0544)
    expect((rate["standard_error"], score["standard_error"]) == (0.4714, 0.3432), "each measure has its own standard error")
    # by hand: 3 passes in 6 vary by 0.3, and 3 in 3 by nothing. Pooled that is 5 x 0.3 / 7, times 1/6 + 1/3: sqrt(0.1071)
    uneven = compare(run({"c": ["1.0", "1.0", "1.0", 0.0, 0.0, 0.0]}), run({"c": ["1.0", "1.0", "1.0"]}))["summary"]["pass_rate"]
    expect((uneven["standard_error"], uneven["larger_than_noise"]) == (0.3273, False), "a side with few attempts, all alike, does not make the noise look small")
    expect(rate["larger_than_noise"] is False and score["larger_than_noise"] is False, "one more pass in three attempts is within noise")
    alone = compare(run({"c": [0.2]}), run({"c": ["1.0"]}))
    expect(alone["summary"]["score"]["larger_than_noise"] is None and "single attempt" in alone["warnings"][0], "one attempt each leaves the noise unknown")

    def excluded(**changes) -> str:
        return compare(run({"c": [0.5, 0.5]}), run({"c": [0.5, 0.5]}, **changes))["excluded"].get("c", "")

    expect(excluded(fixture_sha256="x") == "different inputs; run both again", "runs on different inputs are not compared")
    expect(excluded(time_limit_sec=90) == "different time limit; run both again", "nor are runs with different time limits")
    expect(excluded(oracle_sha256="x") == "different answers or scoring; grade both again", "nor are results from different answers")
    expect(excluded(time_limit_sec=None) == "" and excluded(case_version=2) == "", "an unrecorded time limit or a new version number alone is no obstacle")
    pair = [run({"c": [0.5]}, graded_by=g) for g in ("old", "new")]
    expect("graded by different versions" in raises(compare, *pair), "results from different grading code are refused")


def test_grade(scratch: Path) -> None:
    case, folder = Case(CABLE), scratch / "attempt"
    shutil.copytree(case.oracle / "samples" / "pass-reference", folder)
    for made_from, accepted in ((case.pins()["fixture_sha256"], True), ("an older version", False)):
        (folder / "run.json").write_text(json.dumps({"status": "completed", "fixture_sha256": made_from, "time_limit_sec": 1200}), encoding="utf-8")
        problem = raises(grade, case, folder)
        expect(bool(problem) != accepted, "an attempt made from the present inputs is graded" if accepted else "one made from other inputs is refused, not misjudged")
        expect(accepted and grade(case, folder)["time_limit_sec"] == 1200 or "other inputs" in problem, "the time limit is kept with the result" if accepted else "and the message says why")


with tempfile.TemporaryDirectory() as temp:
    for test in (test_pins, test_pins_command, test_grade, test_shared_code):
        place = Path(temp) / test.__name__
        place.mkdir()
        test(place)
    test_score()
    test_compare()
print(f"{len(failures)} problems")
sys.exit(1 if failures else 0)
