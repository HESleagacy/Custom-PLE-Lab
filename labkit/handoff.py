"""Builds the review ZIP from an explicit allowlist, then unpacks it elsewhere and runs it.

The ZIP is for people to read. It is never mounted into a solver's container.
"""

from __future__ import annotations

import hashlib
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from .engine import LAB, SuiteError, case_ids, files_under

ROOT = "ple-lab"  # the one folder everything sits in
SINGLE = ["README.md", "NEXT_CASES.md", "lab.py", "run_harness.py", "adapter/Dockerfile", *(f"adapter/standin/{n}" for n in ("requirements.txt", "serve.py", "submission.yaml")),
          *(f"labkit/{n}.py" for n in ("__init__", "engine", "evaluator", "ifc", "office", "reasons", "shared", "suite", "trace")),
          *(f"panels/{n}.json" for n in ("fast", "comparison", "hard", "release", "official_manifest", "pins")),
          "examples/failure_report.json", "examples/comparison.json"]
PER_CASE = {  # allowed names inside fixtures/<id>/ and oracles/<id>/
    "fixtures": r"brief\.md|inputs/.+\.(md|csv|txt|json|xlsx|docx|pdf|ifc|dxf|png|log|py)|runner/(events\.json|mcp_server\.py)",
    "oracles": r"(case|expected)\.json|(check|policies)\.py|NOTES\.md|samples/.+\.(json|jsonl|md|csv|txt|xlsx|docx|dxf|ifc|zip)"}
FORBIDDEN = {
    "an API key": rb"nvapi-[\w-]{16,}|hf_[A-Za-z0-9]{20,}|sk-[\w-]{20,}|AKIA[0-9A-Z]{16}|AIza[\w-]{30,}",
    "a private key": rb"-----BEGIN [A-Z ]*PRIVATE KEY",
    "an email address": rb"[\w.+-]+@[\w-]+\.(com|org|net|edu|io|ai)\b",
    "a path on someone's computer": rb"/(Users|home)/[a-z]\w+/",
}


def allowlist() -> list:
    """Returns every path that goes in. A file in a case folder that no pattern allows stops the build."""
    paths = list(SINGLE)
    for case_id in case_ids():
        for part, pattern in PER_CASE.items():
            folder = LAB / part / case_id
            for path in files_under(folder):
                name = path.relative_to(folder).as_posix()
                if not re.fullmatch(pattern, name):
                    raise SuiteError(f"{part}/{case_id}/{name} is not on the allowlist")
                paths.append(f"{part}/{case_id}/{name}")
    absent = [p for p in paths if not (LAB / p).is_file()]
    if absent:
        raise SuiteError(f"missing: {', '.join(absent)}")
    return sorted(paths)


def contents(data: bytes) -> bytes:
    """Returns a file's bytes, followed by what is inside it if it is a ZIP, workbook or Word file."""
    if data[:2] != b"PK":
        return data
    try:
        from .office import FormatError, read_zip
        return data + b"\n".join(contents(part) for part in read_zip(data).values())
    except FormatError:
        return data  # one of the deliberately damaged samples


def problems(paths: list) -> list:
    held = {hashlib.sha256(p.read_bytes()).hexdigest() for p in files_under(LAB / "reserved") if p.name != "final_message.md"}  # every sample has the same one
    found = []
    for path in paths:
        data = (LAB / path).read_bytes()
        found += [f"{path} contains {what}" for what, pattern in FORBIDDEN.items() if re.search(pattern, contents(data))]
        if not path.endswith("final_message.md") and hashlib.sha256(data).hexdigest() in held:
            found.append(f"{path} is also a reserved file")
        if re.search(r"(^|/)(\.|__pycache__|runs/|reserved/|authoring/)", path):
            found.append(f"{path} should never be packed")
    return found


def pack(out: Path) -> int:
    paths = allowlist()
    bad = problems(paths)
    if bad:
        raise SuiteError(f"not packed, {len(bad)} problems: " + "; ".join(bad[:10]))
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in paths:
            info = zipfile.ZipInfo(f"{ROOT}/{path}", (2026, 1, 1, 0, 0, 0))  # fixed, so the same files give the same ZIP
            info.compress_type, info.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            archive.writestr(info, (LAB / path).read_bytes())
    print(f"wrote {out}: {len(paths)} files, {out.stat().st_size / 1024:.0f} KB, sha256 {hashlib.sha256(out.read_bytes()).hexdigest()}")
    return check(out, paths)


def check(out: Path, paths: list) -> int:
    """Opens the ZIP, compares its list of files with the allowlist, and runs the unpacked copy."""
    failures = 0

    def report(ok: bool, what: str) -> None:
        nonlocal failures
        failures += not ok
        print(f"{'ok  ' if ok else 'BAD '} {what}")

    with tempfile.TemporaryDirectory() as folder, zipfile.ZipFile(out) as archive:
        report(archive.testzip() is None, "the ZIP opens and every file in it is intact")
        report(sorted(archive.namelist()) == sorted(f"{ROOT}/{p}" for p in paths), "it holds exactly the files on the allowlist")
        archive.extractall(folder)
        lab = Path(folder) / ROOT
        samples = "oracles/civ-takeoff-01a/samples"
        for command, code in ((["oracles/civ-takeoff-01a/check.py", "--output", f"{samples}/pass-reference"], 0),
                              (["oracles/civ-takeoff-01a/check.py", "--output", f"{samples}/fail-newer-revision"], 1),
                              (["lab.py", "fast"], 0), (["lab.py", "list", "--panel", "comparison"], 0), (["lab.py", "list", "--panel", "release"], 2)):
            run = subprocess.run([sys.executable, "-I", *command], cwd=lab, capture_output=True, text=True)
            last = (run.stdout or run.stderr).strip().splitlines()
            report(run.returncode == code, f"unpacked: python3 {' '.join(command)} -> exit {run.returncode}  [{last[0] if 'check.py' in command[0] else last[-1]}]")
    return 1 if failures else 0
