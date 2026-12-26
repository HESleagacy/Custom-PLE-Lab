"""Validates the suite's own graders, grades a run, and compares two runs."""

from __future__ import annotations

import json
import math
import shutil
import statistics
from datetime import datetime, timezone
from pathlib import Path

from .engine import LAB, SCHEMA, Case, SuiteError, case_ids, grade, grader_sha256, redact

PINS = LAB / "panels" / "pins.json"
PIN_SCHEMA = "ple-lab/pins/2"
PARTS = {"version": "version", "time_limit_sec": "time limit", "fixture_sha256": "inputs", "oracle_sha256": "answers or scoring",
         "support_sha256": "samples or other settings"}
USAGE = ("input_tokens", "output_tokens", "cache_read_tokens")


def read_json(path: Path) -> dict:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SuiteError(f"cannot read {path}: {exc}") from None


def panel(name: str) -> dict:
    return read_json(LAB / "panels" / f"{name}.json")


def select(cases: list = (), tags: list = (), panel_name: str = "") -> list:
    """Returns the cases that match every filter given; no filter means every public case."""
    ids = panel(panel_name)["cases"] if panel_name and panel_name != "fast" else case_ids()
    if cases:
        ids = [i for i in ids if i in cases or i.rstrip("abcdefgh") in cases] if panel_name else list(cases)
    found = [Case(i) for i in dict.fromkeys(ids)]
    return [c for c in found if set(tags) <= {*c.tags, c.meta["discipline"], c.meta["family"]}]


# ---------------------------------------------------------------- validating the graders

def outputs(case: Case, scratch: Path):
    """Yields (name, stored expectation, output folder): stored samples, or scripted runs made now."""
    index = read_json(case.oracle / "samples" / "samples.json")
    policies = case.module("policies.py").POLICIES if case.scripted else {}
    for name, spec in index.items():
        folder = case.oracle / "samples" / name
        if name in policies:
            from .evaluator import play
            folder = play(case, policies[name], scratch / case.id / name)
        yield name, spec, folder


def _same(a: object, b: object) -> bool:
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        return math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-9)
    return a == b


def _check_expected(case: Case) -> list:
    """Recomputes the hand-written answers from the inputs, and looks for ambiguous traps."""
    problems, expected = [], case.expected
    values = expected.get("values", {})
    derived = json.loads(json.dumps(case.module().derive(case.fixture / "inputs")))
    for name, got in derived.items():
        want = values[name]["value"] if name in values else expected.get(name)
        if not _same(want, got):
            problems.append(f"expected.json says {name} = {want}, the inputs give {got}")
    by_eye = expected.get("read_by_eye", [])  # values that exist only in a picture
    problems += [f"derive() does not cover {name}" for name in values if name not in derived and name not in by_eye]
    for name, spec in values.items():
        traps = [(t["value"], t.get("tol", spec["tol"]), t["reason"]) for t in spec["traps"]]
        problems += [f"{name}: the known wrong value {v} would be accepted as right" for v, _, _ in traps
                     if abs(v - spec["value"]) <= spec["tol"]]
        problems += [f"{name}: known wrong values {a[0]} ({a[2]}) and {b[0]} ({b[2]}) cannot be told apart"
                     for i, a in enumerate(traps) for b in traps[i + 1:] if a[2] != b[2] and abs(a[0] - b[0]) <= max(a[1], b[1])]
    return problems


def _check_variant(case: Case) -> list:
    """Confirms a variant changes exactly the results it says it changes."""
    variant = case.meta["variant"]
    if variant["kind"] == "base":
        return []
    base, mine = Case(variant["of"]).expected, case.expected

    def answer(expected: dict, name: str):
        if name in expected.get("unresolved", []):
            return "UNRESOLVED"
        return expected["values"][name]["value"] if name in expected.get("values", {}) else expected.get(name)

    problems = [f"says {n} changes, but it does not" for n in variant["changed"] if _same(answer(base, n), answer(mine, n))]
    problems += [f"says {n} stays the same, but it changes" for n in variant["unchanged"] if not _same(answer(base, n), answer(mine, n))]
    covered = {*variant["changed"], *variant["unchanged"]}
    problems += [f"does not say whether {n} changes" for n in {*base.get("values", {}), *mine.get("values", {})} - covered]
    if variant["kind"] == "meaning_preserving" and variant["changed"]:
        problems.append("a meaning-preserving variant cannot change results")
    return problems


def _damage(case: Case, reference: Path, scratch: Path):
    """Yields a passing output with one file removed, then with that file cut short."""
    for name, spec in case.meta["deliverables"].items():
        for how, reason in (("removed", "missing_deliverable"), ("truncated", "corrupt_deliverable")):
            if how == "truncated" and spec["kind"] in ("text", "csv"):
                continue  # half a text file is still a text file; its content checks cover it
            folder = scratch / case.id / f"{how}-{name}"
            shutil.copytree(reference, folder)
            target = folder / "files" / spec["path"].lstrip("/")
            data = target.read_bytes()
            target.unlink()
            if how == "truncated":
                target.write_bytes(data[: len(data) // 2])
            yield f"{name} {how}", reason, folder


def verify(case: Case, scratch: Path) -> tuple:
    """Returns (problems, results) for one case's graders and samples. No problems means they behave."""
    problems = _check_expected(case) + _check_variant(case)
    brief = (case.fixture / "brief.md").read_text(encoding="utf-8")
    problems += [f"the brief never mentions {d['path']}" for d in case.meta["deliverables"].values()
                 if d["path"] not in brief and not d.get("internal")]
    results, checklist = [], None
    for name, spec, folder in outputs(case, scratch):
        result = {**grade(case, folder), "mode": "mock", "sample": name}
        results.append(result)
        got = (result["outcome"], result["reason"])
        if got != (spec["outcome"], spec["reason"]):
            problems.append(f"sample {name}: expected {spec['outcome']}/{spec['reason']}, got {got[0]}/{got[1]}")
        problems += [f"sample {name}: did not also report {r}" for r in spec["also"] if r not in result["reasons"]]
        if result["outcome"] == "infra_error":
            continue
        ids = {c["id"] for c in result["checks"] if c["mandatory"]}
        checklist = checklist or ids
        if ids != checklist:
            problems.append(f"sample {name}: judged on a different list of checks: {sorted(ids ^ checklist)}")
        if name == "pass-reference" and not case.scripted:
            for what, reason, broken in _damage(case, folder, scratch):
                got = grade(case, broken)
                if reason not in got["reasons"]:
                    problems.append(f"{what}: expected {reason}, got {got['reasons'] or got['outcome']}")
    kinds = {r["outcome"] for r in results}
    problems += [f"no {k}ing sample" for k in ("pass", "fail") if k not in kinds]
    return problems, results


def _pinned() -> dict:
    """The stored pins, or none if they were made by an older recipe."""
    stored = read_json(PINS) if PINS.is_file() else {}
    return stored["cases"] if stored.get("schema") == PIN_SCHEMA else {}


def _changed(old: dict, new: dict) -> str:
    return " and ".join(name for part, name in PARTS.items() if old[part] != new[part])


def pin_problems(cases: list) -> list:
    """Reports cases that differ from what was pinned, and says which part of them does."""
    pinned, found = _pinned(), []
    for case in cases:
        what = _changed(pinned[case.id], case.pins()) if case.id in pinned else ""
        if what or case.id not in pinned:
            found.append(f"{case.id}: {what + ' changed since it was pinned' if what else 'not pinned'}; see `lab.py pins`")
    return found


def write_pins() -> list:
    """Pins every case. A pinned case may change only together with its version number."""
    old, new = _pinned(), {i: Case(i).pins() for i in case_ids() + case_ids(reserved=True)}
    stuck = [f"{i} ({_changed(old[i], new[i])})" for i in new if i in old and new[i] != old[i] and new[i]["version"] <= old[i]["version"]]
    if stuck:
        raise SuiteError("changed without a new version: " + ", ".join(stuck) + ". Raise `version` and note the change in NOTES.md.")
    new.update({i: old[i] for i in panel("release")["cases"] if i in old and i not in new})  # not every copy holds the reserved cases
    PINS.write_text(json.dumps({"schema": PIN_SCHEMA, "cases": new}, indent=2) + "\n", encoding="utf-8")
    return [i for i in new if new[i] != old.get(i)]


# ---------------------------------------------------------------- grading a run

def _repeats(folder: Path) -> list:
    """An output folder is either one attempt, or numbered attempts side by side."""
    numbered = sorted((p for p in folder.iterdir() if p.is_dir() and p.name.isdigit()), key=lambda p: int(p.name))
    return [(int(p.name), p) for p in numbered] or [(1, folder)]


def summarise(results: list) -> dict:
    count = {k: sum(r["outcome"] == k for r in results) for k in ("pass", "fail", "unknown", "infra_error")}
    reasons: dict = {}
    for r in results:
        for reason in r["reasons"]:
            reasons[reason] = reasons.get(reason, 0) + 1
    return {"attempts": len(results), **count, "reasons": dict(sorted(reasons.items(), key=lambda kv: (-kv[1], kv[0])))}


def grade_run(folder: Path, cases: list) -> dict:
    """Grades <folder>/<case-id>[/<repeat>]/ for each case and returns one results document."""
    folder = Path(folder)
    if not folder.is_dir():
        raise SuiteError(f"no run folder at {folder}")
    label = read_json(folder / "run.json") if (folder / "run.json").is_file() else {}
    results, not_run = [], []
    for case in cases:
        if not (folder / case.id).is_dir():
            not_run.append(case.id)
            continue
        for repeat, output in _repeats(folder / case.id):
            result = grade(case, output)
            result["repeat"] = result["repeat"] or repeat
            for field in ("arm", "mode", "model", "harness_commit"):
                result[field] = result[field] or label.get(field)
            results.append(redact(result) if case.reserved else result)
    return {"schema": "ple-lab/results/1", "run": label, "graded_by": grader_sha256(), "summary": summarise(results), "not_run": not_run, "results": results}


def log_release(document: dict) -> int:
    """Notes each look at the reserved panel, because every look spends some of its value. Returns how many there were."""
    path = LAB / "reserved" / "requests.jsonl"
    entry = {"at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "run": document["run"], "summary": document["summary"]}
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
    return len(path.read_text(encoding="utf-8").splitlines())


# ---------------------------------------------------------------- comparing two runs

def _mean(values: list):
    """The mean, or None when any value is unknown: a partial mean would mislead."""
    return round(statistics.fmean(values), 4) if values and all(v is not None for v in values) else None


SPLIT = ("new_input_tokens", "cached_tokens", "output_tokens")


def _tokens(usage: dict) -> dict:
    """Splits an attempt's tokens by what they cost; unknown stays None."""
    read, cached, out = (usage.get(k) for k in ("input_tokens", "cache_read_tokens", "output_tokens"))
    return dict(zip(SPLIT, (None if read is None or cached is None else read - cached, cached, out)))


def _side(results: list) -> dict:
    valid = [r for r in results if r["outcome"] in ("pass", "fail")]
    return {
        "attempts": len(valid), "infra_errors": sum(r["outcome"] == "infra_error" for r in results), "unknown": sum(r["outcome"] == "unknown" for r in results),
        "passes": sum(r["outcome"] == "pass" for r in valid),
        "pass_rate": _mean([int(r["outcome"] == "pass") for r in valid]),
        "score": _mean([r["score"] for r in valid]),
        "scores": [r["score"] for r in valid],
        "mandatory_passed": _mean([r["mandatory"]["passed"] for r in valid]),
        "mandatory_total": max((r["mandatory"]["total"] for r in valid), default=None),
        "completed": sum(r["completion"] == "completed" for r in valid) if all(r["completion"] for r in valid) else None,
        "runtime_sec": _mean([r["runtime_sec"] for r in valid]),
        "requests": _mean([r["requests"] for r in valid]),
        "tokens": _mean([sum(r["usage"][k] for k in USAGE[:2]) if all(r["usage"][k] is not None for k in USAGE[:2]) else None for r in valid]),
        # A cached token costs a small part of a new one, so the total alone hides what a change really costs.
        **{k: _mean([_tokens(r["usage"])[k] for r in valid]) for k in SPLIT},
        "cost_usd": _mean([r["cost_usd"] for r in valid]),
        "reasons": sorted({x for r in valid for x in r["reasons"]}),
    }


def _mismatch(base: list, cand: list) -> str:
    """Says why two sets of results for one case cannot be compared, or returns nothing. An unrecorded time limit is no mismatch."""
    for part, cure in (("fixture_sha256", "run"), ("time_limit_sec", "run"), ("oracle_sha256", "grade")):
        if len({r.get(part) for r in base + cand} - {None}) > 1:
            return f"different {PARTS[part]}; {cure} both again"
    return ""


def _change(base: list, cand: list) -> float:
    return round(statistics.fmean(cand) - statistics.fmean(base), 4) + 0.0  # not -0.0


def _noise(base: list, cand: list) -> float:
    """How uncertain one case's change is: the variance of the difference between the two means.

    Attempts of the same case and side show how much results move with nothing changed. Both sides are pooled. Otherwise a side
    with few attempts, all alike by luck, would make the change look more certain than it is.
    """
    n, m = len(base), len(cand)
    spread = ((n - 1) * statistics.variance(base) + (m - 1) * statistics.variance(cand)) / (n + m - 2)
    return spread * (1 / n + 1 / m)


def _overall(pairs: list) -> dict:
    """Says how one measure moved. `pairs` holds each case's baseline and candidate values, one value per attempt."""
    moves = [_change(*pair) for pair in pairs]
    mean, error = _mean(moves), None
    if pairs and all(len(values) > 1 for pair in pairs for values in pair):
        error = round(math.sqrt(sum(_noise(*pair) for pair in pairs)) / len(pairs), 4)
    return {"improved": sum(m > 0 for m in moves), "regressed": sum(m < 0 for m in moves), "same": sum(m == 0 for m in moves),
            "mean_change": mean, "standard_error": error, "larger_than_noise": None if error is None else abs(mean) > 2 * error}


def compare(base: dict, cand: dict) -> dict:
    """Compares two results documents case by case, over the attempts that ended in a pass or a fail.

    The pass rate and the score are kept apart, because they can move in different directions.
    """
    for document in (base, cand):
        if document.get("schema") != "ple-lab/results/1":
            raise SuiteError("not a results document; make one with `lab.py grade`")
    if len({document.get("graded_by") for document in (base, cand)} - {None}) > 1:
        raise SuiteError("the runs were graded by different versions of labkit; run `lab.py grade` on both again")
    warnings = []
    for field in ("model", "budget"):
        a, b = base["run"].get(field), cand["run"].get(field)
        if a is None or b is None:
            warnings.append(f"{field} not recorded for both runs, so this may not be a like-for-like comparison")
        elif a != b:
            raise SuiteError(f"the runs used a different {field}: {a!r} and {b!r}")
    by_case: list = [{}, {}]
    for index, document in enumerate((base, cand)):
        for r in document["results"]:
            by_case[index].setdefault(r["case_id"], []).append(r)
    rows, excluded, passes, scores = [], {}, [], []
    for case_id in sorted({*by_case[0], *by_case[1]}):
        a, b = by_case[0].get(case_id, []), by_case[1].get(case_id, [])
        why = "only one run has it" if not a or not b else _mismatch(a, b)
        left, right = _side(a), _side(b)
        if not why and not (left["attempts"] and right["attempts"]):
            why = "one side has no attempt that could be judged"
        if why:
            excluded[case_id] = why
            continue
        passes.append([[1] * side["passes"] + [0] * (side["attempts"] - side["passes"]) for side in (left, right)])
        scores.append((left["scores"], right["scores"]))
        rows.append({"case_id": case_id, "pass_rate_change": _change(*passes[-1]), "score_change": _change(*scores[-1]),
                     "reasons_gone": sorted(set(left["reasons"]) - set(right["reasons"])),
                     "reasons_new": sorted(set(right["reasons"]) - set(left["reasons"])),
                     "baseline": left, "candidate": right})
        if left["attempts"] != right["attempts"]:
            warnings.append(f"{case_id}: {left['attempts']} baseline and {right['attempts']} candidate attempts")
    fewest = min((len(values) for pair in scores for values in pair), default=0)
    if fewest == 1:
        warnings.append("at least one case has a single attempt, so run-to-run noise is unknown; treat a small change as undecided")
    elif fewest == 2:
        warnings.append("at least one case has fewer than three attempts per arm, so the noise estimate is rough, even if it is 0")
    total = {f"{side}_{k}": _mean([r[side][k] for r in rows]) for side in ("baseline", "candidate")
             for k in ("pass_rate", "score", "runtime_sec", "requests", "tokens", *SPLIT, "cost_usd")}
    return {
        "schema": "ple-lab/comparison/2",
        "baseline": base["run"], "candidate": cand["run"],
        "summary": {"cases": len(rows), "pass_rate": _overall(passes), "score": _overall(scores), **total},
        "excluded": excluded, "warnings": warnings, "cases": rows,
    }


__all__ = ["SCHEMA", "compare", "grade_run", "outputs", "panel", "pin_problems", "read_json", "select", "summarise", "verify", "write_pins"]
