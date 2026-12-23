"""Writes a case's generated files: brief, inputs, expected values and samples.

Hand-written files (each oracle's check.py and NOTES.md) are never touched.
Expected values are typed in as literals here, worked out by hand; `lab.py
selftest` recomputes them from the written inputs with the checker's `derive`.
"""

from __future__ import annotations

import csv
import io
import json
import re
import shutil
import sys
import textwrap
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))

from labkit import office  # noqa: E402  (needs the path above)

UNRESOLVED_RULE = (
    "If something you need is missing from the folder, do not estimate it. Finish everything else, "
    "write `UNRESOLVED` in place of the value, and"
)


def text(body: str) -> str:
    return textwrap.dedent(body).strip("\n") + "\n"


def brief(body: str) -> str:
    """Reflows the prose paragraphs of a brief, leaving headings, lists, code and tables as typed."""
    blocks = re.split(r"\n\s*\n", text(body).strip("\n"))
    prose = [b if re.match(r"[#\-|\s]|```|\d+\.", b) else textwrap.fill(" ".join(b.split()), 112, break_long_words=False, break_on_hyphens=False)
             for b in blocks]
    return "\n\n".join(prose) + "\n"


def to_csv(rows: list) -> str:
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows(rows)
    return out.getvalue()


def to_json(value: object) -> str:
    return json.dumps(value, indent=2, ensure_ascii=False) + "\n"


def put(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data.encode("utf-8") if isinstance(data, str) else data)


def value(number: float, tol: float, unit: str = "", traps: list = ()) -> dict:
    """An expected number; each trap is (wrong value, reason, why)."""
    return {"value": number, "tol": tol, "unit": unit, "traps": [{"value": v, "reason": r, "why": w} for v, r, w in traps]}


def near(number: float, unit: str = "", traps: list = (), percent: float = 0.5) -> dict:
    """An expected number with a relative tolerance."""
    return value(number, round(abs(number) * percent / 100, 6), unit, traps)


def sample(outcome: str, files: dict, why: str, reason: str = None, also: list = (), run: dict = None, message: str = None) -> dict:
    """One stored output. `files` maps container paths to content; `also` lists further reasons it must report."""
    return {"outcome": outcome, "reason": reason, "also": list(also), "why": why, "files": files, "run": run, "message": message}


def scripted(outcome: str, why: str, reason: str = None, also: list = ()) -> dict:
    """A sample made by running the policy of the same name in the oracle's policies.py."""
    return {"outcome": outcome, "reason": reason, "also": list(also), "why": why, "files": None}


def write_case(case_id: str, *, brief: str, inputs: dict, meta: dict, expected: dict, samples: dict,
               runner: dict = None, reserved: bool = False) -> None:
    root = LAB / "reserved" if reserved else LAB
    fixture, oracle = root / "fixtures" / case_id, root / "oracles" / case_id
    shutil.rmtree(fixture, ignore_errors=True)
    shutil.rmtree(oracle / "samples", ignore_errors=True)
    put(fixture / "brief.md", brief)
    for name, data in inputs.items():
        put(fixture / "inputs" / name, data)
    for name, data in (runner or {}).items():
        put(fixture / "runner" / name, data)
    put(oracle / "case.json", to_json({"id": case_id, **meta}))
    put(oracle / "expected.json", to_json(expected))
    index = {}
    for name, s in samples.items():
        index[name] = {k: s[k] for k in ("outcome", "reason", "also", "why")}
        if s["files"] is None:
            continue
        folder = oracle / "samples" / name
        for path, data in s["files"].items():
            put(folder / "files" / path.lstrip("/"), data)
        folder.mkdir(parents=True, exist_ok=True)
        if s["run"] is not None:
            put(folder / "run.json", to_json(s["run"]))
        put(folder / "final_message.md", (s["message"] or "Delivered the files the brief asked for.") + "\n")
    put(oracle / "samples" / "samples.json", to_json(index))


def drop(files: dict, *paths: str) -> dict:
    return {k: v for k, v in files.items() if k not in paths}


__all__ = ["LAB", "UNRESOLVED_RULE", "brief", "drop", "near", "office", "put", "sample", "scripted", "text", "to_csv", "to_json", "value", "write_case"]
