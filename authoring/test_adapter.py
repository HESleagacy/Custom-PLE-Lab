"""Tests the parts of run_harness.py that need neither Docker nor a model. Run it like the script itself:

    uv run --project ple --python 3.12 python ple-lab/authoring/test_adapter.py

For the rest, rehearse with adapter/standin (see README.md).
"""

import argparse
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))

import run_harness as rh  # noqa: E402  (needs the path above)
from labkit.engine import Case, SuiteError, grade  # noqa: E402

failures = []


def expect(ok: bool, what: str) -> None:
    print(f"{'ok  ' if ok else 'BAD '} {what}")
    if not ok:
        failures.append(what)


def raises(kind, call, *args) -> str:
    try:
        call(*args)
    except kind as exc:
        return str(exc)
    return ""


def archive(entries: list) -> bytes:
    """Builds what `docker cp` would send. An entry is (name, content), or (name, type, link target)."""
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w") as tar:
        for name, *rest in entries:
            info = tarfile.TarInfo(name)
            if len(rest) == 2:
                info.type, info.linkname = rest
                tar.addfile(info)
            else:
                info.size = len(rest[0])
                tar.addfile(info, io.BytesIO(rest[0]))
    return out.getvalue()


def test_collect(scratch: Path) -> None:
    """Uses a stand-in `docker` command that prints an archive."""
    tools = scratch / "bin"
    tools.mkdir()
    (tools / "docker").write_text(f'#!/bin/sh\n[ "$1" = cp ] && cat "{scratch}/sent.tar"\nexit 0\n')
    (tools / "docker").chmod(0o755)
    os.environ["PATH"] = f"{tools}:{os.environ['PATH']}"

    def collected(data: bytes, name: str, wanted: set = frozenset()) -> tuple:
        (scratch / "sent.tar").write_bytes(data)
        folder = scratch / name
        return rh.collect("x", wanted, folder), {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()}

    notes, files = collected(archive([("app/out/a.csv", b"1"), ("app/inputs/plan.txt", b"in"), ("app/notes/b.md", b"2"), ("app/out/link", tarfile.SYMTYPE, "/etc/passwd"),
                                      ("app/out/twin.csv", tarfile.LNKTYPE, "app/out/a.csv"), ("app/out/host", tarfile.LNKTYPE, "/etc/hosts"), ("app/../../escape", b"x"), ("/etc/escape", b"x")]), "plain")
    expect(files == {"app/out/a.csv": b"1", "app/notes/b.md": b"2", "app/out/twin.csv": b"1"}, "copies files and hard links; leaves inputs, links and paths that point outside")
    expect(len(notes) == 2 and "/app/out/link" in notes[0] and "/app/out/host" in notes[1], "says which links it left, and never follows one to this machine's files")
    expect(not (scratch / "escape").exists() and not (scratch.parent / "escape").exists(), "nothing was written outside the folder")
    same_disk = (scratch / "BIN").exists()
    for order in ([("app/out/Basis.md", b"other"), ("app/out/basis.md", b"right")], [("app/out/basis.md", b"right"), ("app/out/Basis.md", b"other")]):
        notes, files = collected(archive(order), f"capitals-{order[0][0][8]}", {"app/out/basis.md"})
        expect(files.get("app/out/basis.md") == b"right" and (bool(notes) or not same_disk), f"keeps the file the brief asks for when {order[0][0]} comes first")
    limit, rh.MAX_COLLECT = rh.MAX_COLLECT, 10
    notes, files = collected(archive([("app/a", b"12345"), ("app/b", b"1234567"), ("app/out/c", b"123456789")]), "large", {"app/out/c"})
    rh.MAX_COLLECT = limit
    expect(files == {"app/a": b"12345", "app/out/c": b"123456789"} and "/app/b was not kept" in notes[0], "leaves what is too large, says so, and still keeps the file the brief asks for")
    expect(bool(raises(rh.stack.InfraError, collected, b"", "gone")), "a container that is gone is an infrastructure fault")
    whole = archive([("app/out/a", b"x" * 5000)])
    expect(bool(raises(rh.stack.InfraError, collected, whole[:3000], "cut")), "a copy that breaks off is an infrastructure fault")


def test_commits(scratch: Path) -> None:
    rh.CACHE = scratch / "cache"
    repo = scratch / "repo"
    repo.mkdir()
    text = "# note\nname: demo\nmodel_api: google-cloud/claude-opus-5-5\ninstall: >-\n  echo one\n  && echo two\nserve: run\n"
    (repo / "submission.yaml").write_text(text)
    for command in (["init", "-q"], ["add", "."], ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "one"], ["branch", "keep"]):
        subprocess.run(["git", "-C", str(repo), *command], check=True)
    before = rh.git(repo, "for-each-ref"), rh.git(repo, "status", "--porcelain", "--branch")
    (scratch / "key.env").write_text("NVIDIA_API_KEY=secret-value-1\n")
    os.environ.pop("MODEL_API_KEY", None)

    def arm(given: str, **changes) -> rh.Arm:
        return rh.Arm(given, argparse.Namespace(**{"model": "", "model_url": "", "model_base_url": None, "env_file": None, "no_model": False, **changes}))

    plain, changed = arm(f"a={repo}@keep"), arm(f"b={repo}@keep", model="openai-compatible/x/y", model_url="https://integrate.api.nvidia.com/v1", env_file=str(scratch / "key.env"))
    expect((plain.src / "submission.yaml").read_text() == text and plain.sub.model.api == "google-cloud/claude-opus-5-5", "exports a commit unchanged")
    expect((changed.sub.model.api, changed.sub.model.base_url, changed.sub.install) == ("openai-compatible/x/y", "https://integrate.api.nvidia.com/v1", plain.sub.install), "--model changes the model and nothing else")
    expect((rh.git(repo, "for-each-ref"), rh.git(repo, "status", "--porcelain", "--branch")) == before, "the repository is left as it was")
    expect(changed.problem() == "" and "MODEL_PROXY_KEY" in plain.problem(), "finds the NVIDIA key, and says which settings are missing")
    elsewhere = arm(f"c={repo}@keep", model="openai-compatible/x/y", model_url="https://example.org/v1", env_file=str(scratch / "key.env"))
    expect("MODEL_API_KEY" in elsewhere.problem() and "secret-value-1" not in elsewhere.values.get("MODEL_API_KEY", ""), "never offers the NVIDIA key to another host")
    expect(changed.hidden.get("NVIDIA_API_KEY") == "secret-value-1" and "secret-value-1" not in rh.check.scrub("key secret-value-1 used", changed.hidden), "keys are masked in logs")
    (repo / "submission.yaml").write_text(text + "# edited\n")
    expect(arm(f"d={repo}").commit.endswith("+uncommitted"), "a folder with uncommitted changes is labelled so")
    for given, why in ((f"e={repo}@nothing", "git rev-parse"), ("f=/no/such/folder", "no folder"), ("nothing", "write NAME="), (f"g={scratch}", "no submission.yaml")):
        expect(why in raises(SuiteError, arm, given), f"explains a wrong harness: {given.split('=')[-1].rsplit('/', 1)[-1]}")
    expect("--model needs" in raises(SuiteError, lambda: arm(f"h={repo}", model="openai-compatible/x")), "--model never edits your folder")


def test_plan(scratch: Path) -> None:
    arms = [argparse.Namespace(name="base"), argparse.Namespace(name="cand")]
    cases = [Case("civ-takeoff-01a"), Case("civ-takeoff-01c")]

    def order() -> list:
        return [f"{a.name[0]}{c.id[-1]}" for a, c in rh.plan(arms, cases, 2, scratch / "run")]

    expect(order() == ["ba", "ca", "cc", "bc", "ca", "ba", "bc", "cc"], "the harnesses take turns going first")
    good = {"infrastructure_error": False, **rh.asked(cases[0])}
    for number, record in ((1, good), (2, {**good, "infrastructure_error": True})):
        folder = scratch / "run" / "base" / "civ-takeoff-01a" / str(number)
        folder.mkdir(parents=True)
        (folder / "run.json").write_text(json.dumps(record))
    expect(order() == ["ca", "cc", "bc", "ca", "ba", "bc", "cc"], "a finished attempt is not repeated, and one that met a fault is")
    for what, other in (("fixture_sha256", "other"), ("time_limit_sec", 1)):
        (folder / "run.json").write_text(json.dumps({**good, what: other}))
        expect("has changed since" in raises(SuiteError, order), f"a run is not continued after a case's {what} changed")
    with rh.only_one(scratch / "run"):
        expect("another run is using" in raises(SuiteError, lambda: rh.only_one(scratch / "run").__enter__()), "two runs cannot share a folder")
    with rh.only_one(scratch / "run"):
        expect(True, "a folder is free again once its run has ended")


def test_inputs(scratch: Path) -> None:
    folder = scratch / "inputs"
    (folder / "sub").mkdir(parents=True)
    for name, when in (("old.txt", 1), ("sub/new.txt", 2_000_000_000), (".DS_Store", 5)):
        (folder / name).write_text(name)
        os.utime(folder / name, (when, when))
    with tarfile.open(fileobj=io.BytesIO(rh.packed(folder))) as tar:
        members = tar.getmembers()
    expect(sorted(m.name for m in members) == ["inputs", "inputs/old.txt", "inputs/sub", "inputs/sub/new.txt"], "packs the inputs without this machine's clutter")
    expect({(m.uid, m.gid, m.mtime) for m in members} == {(0, 0, 1796083200)}, "every input has the same owner and date")


def test_faults() -> None:
    def fault(models: list, tokens: int, *events, status: str = "completed", **kinds) -> str:
        outcome = rh.relay.Outcome(models=models, status=status, kinds=kinds)
        outcome.usage["output_tokens"] = tokens
        return rh.model_fault(outcome, "\n".join(json.dumps(e) for e in events) + "\n... [cut] ...\n{broken")

    failed, allowed = {"kind": "failed", "host": "m", "error": "refused"}, {"kind": "allowed", "host": "m"}
    expect("no connection" in fault([], 0, failed), "no connection to the model is a fault")
    expect(fault(["m"], 50, failed, allowed) == "", "one address failing while another works is not")
    expect("no output" in fault(["m"], 0, allowed), "a model that never says anything is a fault")
    expect(fault([], 0, allowed) == "" and fault(["m"], 9, allowed) == "", "a harness that reports no usage, or a working model, is not")
    expect(all("without an answer" in fault([], 0, allowed, status=s, http=3) for s in ("error", "interrupted")), "a model that hangs until the end is a fault")
    expect(fault([], 0, status="error") == "", "a harness that breaks before it calls the model has failed")
    expect(fault([], 0, allowed, status="error", exec=2) == "", "so has one that breaks after it started work")


def test_capitals(scratch: Path) -> None:
    case = Case("civ-takeoff-01a")
    folder = scratch / "capitals"
    shutil.copytree(case.oracle / "samples" / "pass-reference", folder)
    expect(grade(case, folder)["outcome"] == "pass", "the reference output passes")
    out = folder / "files" / "app" / "out"
    (out / "basis.md").rename(out / "Basis.md")
    result = grade(case, folder)
    expect(result["reason"] == "wrong_path", "a file name with other capitals fails here as it would on Linux")


with tempfile.TemporaryDirectory() as temp:
    for test in (test_commits, test_plan, test_capitals, test_inputs, test_collect):
        place = Path(temp).resolve() / test.__name__
        place.mkdir()
        test(place)
    test_faults()
print(f"{len(failures)} problems")
sys.exit(1 if failures else 0)
