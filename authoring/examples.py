"""Rebuilds examples/ from stored samples: one failure report, and one comparison of two mock runs.

    python3 authoring/examples.py
"""

import json
import shutil
import sys
import tempfile
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))

from labkit import Case, suite  # noqa: E402

# case -> stored sample for each repeat. The candidate gains on two cases and loses the counterfactual twin of a third.
RUNS = {
    "baseline": {"civ-takeoff-01a": ["fail-newer-revision", "fail-newer-revision"], "ele-feeder-01a": ["fail-ampacity-only", "pass-costlier"],
                 "str-loadpath-01c": ["pass-reference", "pass-reference"]},
    "candidate": {"civ-takeoff-01a": ["pass-reference", "pass-other-layout"], "ele-feeder-01a": ["pass-reference", "pass-costlier"],
                  "str-loadpath-01c": ["fail-always-revise", "pass-reference"]},
}
# The candidate's cost was not recorded, so it must come out as unknown, not zero
RECORD = {"baseline": {"seconds": 210, "requests": 31, "usage": {"input_tokens": 41000, "output_tokens": 5200, "cache_read_tokens": 0}, "cost_usd": 0.34},
          "candidate": {"seconds": 260, "requests": 36, "usage": {"input_tokens": 52000, "output_tokens": 6100, "cache_read_tokens": 0}}}


def mock_run(folder: Path, arm: str) -> dict:
    for case_id, samples in RUNS[arm].items():
        for repeat, sample in enumerate(samples, 1):
            target = folder / arm / case_id / str(repeat)
            shutil.copytree(LAB / "oracles" / case_id / "samples" / sample, target)
            (target / "run.json").write_text(json.dumps({"status": "completed", **RECORD[arm]}), encoding="utf-8")
    label = {"label": f"example {arm}", "arm": arm, "mode": "mock", "model": "none (stored samples)", "harness_commit": None, "budget": {"agent_timeout_sec": 1200}}
    (folder / arm / "run.json").write_text(json.dumps(label), encoding="utf-8")
    return suite.grade_run(folder / arm, [Case(c) for c in RUNS[arm]])


def write(name: str, document: dict) -> None:
    (LAB / "examples").mkdir(exist_ok=True)
    (LAB / "examples" / name).write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote examples/{name}")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as scratch:
        baseline, candidate = (mock_run(Path(scratch), arm) for arm in ("baseline", "candidate"))
    write("failure_report.json", baseline["results"][0])
    write("comparison.json", suite.compare(baseline, candidate))
