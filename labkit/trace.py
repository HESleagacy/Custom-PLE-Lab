"""Turns a private trajectory into counts that are safe to share.

Reads the kit's `trajectory.json` (ATIF-v1.7) and, if given, the run's console log. The result holds numbers
only: no commands, paths, task text or model output. Anything the files do not say is null, not zero.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

from .engine import SuiteError

RECORD_CAP = 20_000  # the kit keeps this much of each reply, so a longer one was at least this long
KINDS = ("exec", "read_file", "write_file", "http")
LOG_LINE = re.compile(r"\b(exec|read_file|write_file|http) \{.*\((\d+(?:\.\d+)?)s\)\s*$")


def _ratio(part: int, whole: int):
    return round(part / whole, 3) if whole else None


def summarise(trajectory: Path, log: Path = None) -> dict:
    """Returns counts of what the harness did, how often it failed, and how often it repeated itself."""
    try:
        data = json.loads(Path(trajectory).read_text(encoding="utf-8"))
        steps = data["steps"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise SuiteError(f"cannot read a trajectory from {trajectory} ({type(exc).__name__})") from None
    calls, message = [], False
    for step in steps:
        for call, result in zip(step.get("tool_calls") or [], (step.get("observation") or {}).get("results") or []):
            calls.append((call["function_name"], json.dumps(call.get("arguments") or {}, sort_keys=True), str(result.get("content") or "")))
        message |= bool(step.get("source") == "agent" and not step.get("tool_calls") and str(step.get("message") or "").strip())
    codes = [re.match(r"exit_code=(-?\d+)( \(timed out\))?", shown) for kind, _, shown in calls if kind == "exec"]
    failed = [bool(re.match(r"error: |exit_code=(?!0\b)", shown)) for _, _, shown in calls]
    seen: Counter = Counter()
    repeats, blind_retries = 0, 0
    for i, (kind, arguments, _) in enumerate(calls):
        repeats += seen[(kind, arguments)] > 0
        seen[(kind, arguments)] += 1
        blind_retries += i > 0 and failed[i - 1] and calls[i - 1][:2] == (kind, arguments)
    writes = [i for i, (kind, _, _) in enumerate(calls, 1) if kind == "write_file"]
    tokens = data.get("final_metrics") or {}
    seconds = None
    if log is not None:
        times = [LOG_LINE.search(line) for line in Path(log).read_text(encoding="utf-8", errors="replace").splitlines()]
        seconds = {k: round(sum(float(m[2]) for m in times if m and m[1] == k), 1) for k in KINDS}
    return {
        "schema": "ple-lab/trace/1",
        "requests": len(calls),
        "by_kind": {k: sum(c[0] == k for c in calls) for k in KINDS},
        "failed": sum(failed),
        "failed_share": _ratio(sum(failed), len(calls)),
        "exec_nonzero": sum(bool(m) and m[1] != "0" for m in codes),
        "exec_timed_out": sum(bool(m) and bool(m[2]) for m in codes),
        "refused_or_errored": sum(shown.startswith("error: ") for _, _, shown in calls),
        "very_long_replies": sum(len(shown) >= RECORD_CAP for _, _, shown in calls),
        "repeated_requests": repeats,
        "repeated_share": _ratio(repeats, len(calls)),
        "most_repeats_of_one_request": max(seen.values(), default=0),
        "blind_retries": blind_retries,  # the same request again straight after it failed
        "first_file_write_at": _ratio(writes[0], len(calls)) if writes else None,  # shell writes cannot be seen
        "file_writes": len(writes),
        "final_message": message,
        "tokens": {k: tokens.get(f"total_{k}_tokens") for k in ("prompt", "completion", "cached")},
        "seconds_in_requests": seconds,  # null without a log; the rest of the run is mostly the model
    }
