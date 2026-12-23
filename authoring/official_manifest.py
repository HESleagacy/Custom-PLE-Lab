"""Writes panels/official_manifest.json from the public kit, plus revision checks on an authorised dataset checkout.

    python3 authoring/official_manifest.py [--kit ../ple] [--dataset ../Claude/physical-engineerings-last-exam]

It copies the kit's public metadata. From the dataset it reads only release.json, each task's CPU and memory setting, and
file hashes. It never opens instructions, inputs or graders, and it writes no gated text.
"""

import argparse
import json
import re
import subprocess
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
WORLD = "/app/tools/.apps_data/"  # graded only for tasks that run beside the large application images

# My grouping. `project` marks tasks that share at least 85 % of their project files, found by comparing file hashes.
FAMILIES = {
    "roof and diaphragm calculations": ["wind-diaphragm-shear", "seismic-diaphragm-shear", "roof-deck-design"],
    "construction packages": ["eor-review-corrections", "frame-extension-method"],
    "foundation and site design": ["foundation-strategy", "data-center-site-model"],
    "routing through a model": ["data-hall-mep-routing", "data-hall-mep-routing-offset"],
    "mechanical plant packages": ["heat-rejection-life-cycle-cost", "cooling-water-flush-plan"],
    "power distribution packages": ["mv-conveyance-study", "lv-cable-sizing", "data-hall-device-takeoff", "division-26-specifications"],
    "fire engineering memos": ["fire-test-validation-memo", "fire-solve-convergence", "les-mesh-resolution"],
    "site civil documents": ["landscape-sheet-revision", "engineers-estimate-check", "emergency-spillway-check"],
    "ground engineering memos": ["footing-settlement-verification", "fill-compaction-acceptance", "shoring-design-verification"],
    "solar interconnection": ["solar-supplemental-review", "solar-witness-test-package", "pre-application-capacity-response",
                              "permission-to-operate-memo", "backfeed-energization-reply"],
}
SAME_PROJECT = ("fire engineering memos", "site civil documents", "ground engineering memos", "solar interconnection")
# Original cases that practise a similar skill. They share no content with the official task.
PRACTICE = {
    "wind-diaphragm-shear": ["str-loadpath-01", "cal-envelope-01"], "seismic-diaphragm-shear": ["str-loadpath-01", "cal-envelope-01"],
    "roof-deck-design": ["cal-envelope-01"], "eor-review-corrections": ["dlv-package-01", "dep-checkrecord-01"],
    "data-hall-mep-routing": ["mec-route-01"], "data-hall-mep-routing-offset": ["mec-route-01"], "data-center-site-model": ["mec-route-01"],
    "lv-cable-sizing": ["ele-feeder-01"], "mv-conveyance-study": ["ele-feeder-01", "dep-workbook-01"],
    "data-hall-device-takeoff": ["civ-takeoff-01", "cal-rounding-01"], "engineers-estimate-check": ["civ-takeoff-01", "trn-mcp-01"],
    "fire-test-validation-memo": ["doc-memo-01"], "footing-settlement-verification": ["str-loadpath-01", "evd-missing-01"],
    "emergency-spillway-check": ["evd-image-01"], "shoring-design-verification": ["evd-missing-01"],
}
# What the public task table in the kit's eval/README.md says the output is, where the kit's paths do not show it.
PUBLIC_FORMATS = {"fire-test-validation-memo": ["docx"]}

PILOT = ["wind-diaphragm-shear"]
FOLLOW_UP = ["wind-diaphragm-shear", "cooling-water-flush-plan", "lv-cable-sizing", "fire-test-validation-memo", "engineers-estimate-check"]


def run(folder: Path, *command: str) -> str:
    return subprocess.run(["git", "-C", str(folder), *command], capture_output=True, text=True, check=True).stdout.strip()


def kit_tasks(text: str) -> list:
    """Reads the flat list in dev_set.yaml; the standard library has no YAML parser and this file needs none."""
    tasks = []
    for block in re.split(r"(?m)^- (?=id: )", text)[1:]:
        fields = dict(re.findall(r"(?m)^\s*(\w+): (.+)$", block))
        fields["deliverables"] = [p.strip() for p in fields["deliverables"].strip("[]").split(",")]
        tasks.append(fields)
    return tasks


def setting(folder: Path, name: str) -> int:
    return int(re.search(rf"(?m)^{name}\s*=\s*(\d+)", (folder / "task.toml").read_text(encoding="utf-8"))[1])


def build(kit: Path, dataset: Path) -> dict:
    text = (kit / "eval" / "dev_set.yaml").read_text(encoding="utf-8")
    header = dict(re.findall(r"(?m)^(\w+): (\S+)$", text.split("\ntasks:")[0]))
    release = json.loads((dataset / "release.json").read_text(encoding="utf-8"))
    released = {t["task_id"]: t["sha256"] for t in release["tasks"]}
    dirty = sorted({line[3:].strip('"').split("/")[1] for line in run(dataset, "status", "--short").splitlines()})
    family = {task: name for name, members in FAMILIES.items() for task in members}
    tasks = []
    for t in kit_tasks(text):
        folder, name = dataset / "tasks" / t["id"], family[t["id"]]
        formats = sorted({Path(p).suffix[1:] for p in t["deliverables"] if Path(p).suffix and not p.endswith("/")})
        tasks.append({
            "id": t["id"], "title": t["title"], "discipline": t["domain"].replace(" engineering", "").lower(), "grading": t["grading"],
            "family": name, "same_project_as": [m for m in FAMILIES[name] if m != t["id"]] if name in SAME_PROJECT else [],
            "deliverable_formats": formats or PUBLIC_FORMATS.get(t["id"]),
            "graded_from": "named file" if formats else "working folders and the final message",
            "time_limit_min": int(t["time_limit_min"]), "cpus": setting(folder, "cpus"), "memory_gb": setting(folder, "memory_mb") // 1024,
            "large_application_image": WORLD in t["deliverables"], "judge_needed": t["grading"] != "checks",
            "kit_sha256": t["sha256"], "same_in_local_checkout": t["sha256"] == released[t["id"]],
            "practice_cases": PRACTICE.get(t["id"], []),
        })
    differ = [t["id"] for t in tasks if not t["same_in_local_checkout"]]
    count = {mode: sum(t["grading"] == mode for t in tasks) for mode in ("checks", "rubric", "checks-judge")}
    assert len(tasks) == 29 and sorted(family) == sorted(t["id"] for t in tasks), "the kit's task list changed; review FAMILIES"
    assert not set(FOLLOW_UP) & set(differ), "a proposed task differs between revisions"
    return {
        "schema": "ple-lab/official-manifest/1",
        "status": "PROPOSAL. Nothing here has been approved, and no official task was run to prepare it.",
        "sources": {
            "kit": {"repo": "google-research/ple", "commit": run(kit, "rev-parse", "HEAD"), "file": "eval/dev_set.yaml",
                    "tasks_repo": header.get("tasks_repo"), "tasks_revision": header["tasks_revision"]},
            "local_checkout": {"revision": run(dataset, "rev-parse", "HEAD"), "release": release["version"], "clean": not dirty},
            "fields": "id, title, discipline, grading, time limit, formats and kit_sha256 come from the kit. cpus and memory_gb are the "
                      "dataset's container settings. family, same_project_as and practice_cases are ours. deliverable_formats is null where "
                      "the kit names only folders.",
        },
        "counts": {"tasks": len(tasks), **count, "large_application_image": sum(t["large_application_image"] for t in tasks),
                   "rubric_projects": len(SAME_PROJECT)},
        "discrepancies": [
            {"what": "The kit records one dataset revision and the local checkout is another", "tasks_that_differ": differ,
             "do": "Do not mix results for these tasks across the two revisions. Neither proposed panel uses them."},
            {"what": "eval/run.py does not use the revision recorded in dev_set.yaml. It downloads the dataset's latest commit each time and "
                     "writes it to results.json as tasks_revision",
             "do": "Before comparing two runs, check that tasks_revision is the same in both; or give both the same clean checkout with --tasks-dir"},
            {"what": f"Git shows {len(dirty)} modified Word files in the local checkout. They are not edits: the dataset holds pairs of files "
                     "whose names differ only in upper and lower case, and a Mac keeps one of each pair", "tasks_affected": dirty,
             "do": "Leave them alone. Use a Linux checkout for official runs"},
            {"what": "The public website lists solar-witness-test-package as automated checks plus judge; the kit and dataset say rubric",
             "do": "Follow the kit"},
        ],
        "proposals": {
            "pilot": {
                "tasks": PILOT, "status": "proposed",
                "why": ["Automated checks only, so no judge key, cost or variation", "No large application image", "Same content in both dataset revisions",
                        "The team already has one baseline score for it on the development model, so it also tests that the setup repeats"],
                "first_question": "Does the untouched baseline finish, deliver its file and get graded, twice, with similar scores?"},
            "follow_up": {
                "tasks": FOLLOW_UP, "status": "proposed", "repeats_per_arm": 3,
                "why": ["All four disciplines and all three grading modes", "Only one task needs a large application image, and it asks for the least CPU and memory of those twelve",
                        "The two rubric tasks come from different projects", "Same content in both dataset revisions"],
                "limits": ["Five tasks are too few to detect a small gain. With the run-to-run spread published for the full benchmark (about 9 points "
                           "per run), three repeats give a standard error near 3 points on the difference, so read anything under about 6 points as undecided",
                           "Three repeats of both arms is 30 runs. At the paper's average of about $13 a run for this starter harness that is about $400, "
                           "but the cost on the model chosen for the entry is unknown until the pilot measures it"]},
            "splitting": "The 14 rubric tasks use only 4 project workspaces. If some official tasks are kept aside for validation, keep whole "
                         "projects aside, not single tasks.",
        },
        "tasks": tasks,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--kit", type=Path, default=LAB.parent / "ple")
    parser.add_argument("--dataset", type=Path, default=LAB.parent / "Claude" / "physical-engineerings-last-exam")
    args = parser.parse_args()
    target = LAB / "panels" / "official_manifest.json"
    target.write_text(json.dumps(build(args.kit, args.dataset), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {target}")
