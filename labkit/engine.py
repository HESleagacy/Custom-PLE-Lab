"""Grades one case: opens its outputs, runs its checks, records why each failed.

An output folder is laid out like the kit's exported artifacts, so real runs and
samples are graded the same way:

    <output>/files/app/out/...      deliverables at their container paths
    <output>/final_message.md       the closing message (optional)
    <output>/trajectory.json        the kit's ATIF trajectory (optional)
    <output>/run.json               status, seconds, requests, usage (optional)

A plain copy of /app (so <output>/out/...) is accepted too.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import io
import json
import math
import os
import re
import sys
from pathlib import Path

from . import ifc, office
from .reasons import REASONS, category

SCHEMA = "ple-lab/result/1"
LAB = Path(__file__).resolve().parents[1]
MAX_FILE_BYTES = 50 << 20
PLACEHOLDERS = {"tbd", "tba", "to be determined", "to be confirmed", "tbc", "nan", "inf", "xxx", "n/a", "todo", "?"}
BLANKS = {"", "-", "\u2013", "\u2014", "n/a", "na", "all", "none"}
IGNORED = {".DS_Store", "__pycache__"}
UNIT_NAMES = {"sqm": "m2", "m.sq": "m2", "sq.m": "m2", "squaremetres": "m2", "squaremeters": "m2", "cum": "m3", "cu.m": "m3", "cubicmetres": "m3",
              "cubicmeters": "m3", "lm": "m", "metre": "m", "metres": "m", "meter": "m", "meters": "m", "millimetres": "mm", "millimeters": "mm",
              "kn.m": "knm", "n.m": "nm", "kilonewtons": "kn", "percent": "%"}
KNOWN_UNITS = {"m", "mm", "cm", "km", "ft", "in", "yd", "m2", "mm2", "ft2", "yd2", "m3", "ft3", "yd3", "kn", "n", "kip", "kips", "lb", "lbs", "kg", "t", "kpa", "pa",
               "mpa", "psi", "psf", "kw", "w", "mw", "a", "v", "kv", "%", "l/s", "m3/h", "gpm", "kn/m", "kn/m2", "nm", "knm"}


class _Blocked:
    """Stands for a value whose file could not be opened, so its checks are unknown."""

    def __repr__(self) -> str:
        return "<not readable>"

    def __bool__(self) -> bool:
        return False


BLOCKED = _Blocked()


class SuiteError(Exception):
    """The suite itself is wrong or was called wrongly; never a solver result."""


# ---------------------------------------------------------------- cases

def files_under(folder: Path) -> list:
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.rglob("*") if p.is_file() and not IGNORED & set(p.relative_to(folder).parts))


def tree_sha256(folder: Path, extra: bytes = b"") -> str:
    """Hashes a folder the way the kit hashes a task: one `<sha256>  <path>` line per file."""
    lines = "".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(folder).as_posix()}\n" for p in files_under(folder))
    return hashlib.sha256(lines.encode() + extra).hexdigest()


def grader_sha256() -> str:
    """Hashes the code all checkers share. A change to it can change a verdict although no case changed."""
    return hashlib.sha256(b"\0".join((LAB / "labkit" / f"{n}.py").read_bytes() for n in ("engine", "office", "ifc", "shared", "reasons"))).hexdigest()


class Case:
    """One case: its public fixture and its private oracle."""

    def __init__(self, case_id: str, lab: Path = LAB):
        self.id, self.lab = case_id, lab
        for root, reserved in ((lab, False), (lab / "reserved", True)):
            if (root / "oracles" / case_id / "case.json").is_file():
                self.root, self.reserved = root, reserved
                break
        else:
            hint = "it is reserved, and held by the test-suite owner" if case_id.startswith("rsv-") else "run `python3 lab.py list`"
            raise SuiteError(f"no case named {case_id!r} here; {hint}")
        self.oracle = self.root / "oracles" / case_id
        self.fixture = self.root / "fixtures" / case_id
        self.meta = json.loads((self.oracle / "case.json").read_text(encoding="utf-8"))
        self.expected = json.loads((self.oracle / "expected.json").read_text(encoding="utf-8"))
        self.checker = self.root / "oracles" / self.meta.get("checker_from", case_id) / "check.py"

    @property
    def tags(self) -> list:
        return self.meta["tags"]

    @property
    def scripted(self) -> bool:
        """True for a simulated failure: its samples are scripted runs, not stored files."""
        return self._own("policies.py").is_file()

    def _own(self, name: str) -> Path:
        """A variant uses its own file if it has one, and otherwise the one beside its checker."""
        own = self.oracle / name
        return own if own.is_file() else self.checker.parent / name

    def module(self, name: str = "check.py"):
        path = self.checker if name == "check.py" else self._own(name)
        spec = importlib.util.spec_from_file_location(re.sub(r"\W", "_", f"{path.parent.name}_{name}"), path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def pins(self) -> dict:
        """Everything that defines the case, in parts: what a harness gets, what decides its score, and what tests the grader."""
        rest = {**self.meta, "budget": {k: v for k, v in self.meta["budget"].items() if k != "agent_timeout_sec"}}
        version = rest.pop("version")
        scoring = json.dumps([rest.pop("deliverables"), rest.pop("objective", None)], sort_keys=True).encode()
        oracle = hashlib.sha256(b"\0".join([(self.oracle / "expected.json").read_bytes(), self.checker.read_bytes(), scoring]))
        scripts = self._own("policies.py").read_bytes() if self.scripted else b""
        return {
            "version": version,
            "time_limit_sec": self.meta["budget"]["agent_timeout_sec"],
            "fixture_sha256": tree_sha256(self.fixture),
            "oracle_sha256": oracle.hexdigest(),
            "support_sha256": tree_sha256(self.oracle / "samples", json.dumps(rest, sort_keys=True).encode() + b"\0" + scripts),
        }


def case_ids(lab: Path = LAB, reserved: bool = False) -> list:
    root = lab / "reserved" if reserved else lab
    return sorted(p.parent.name for p in (root / "oracles").glob("*/case.json"))


# ---------------------------------------------------------------- parsing helpers

# What may follow an answer without changing it: "6 (5 duty + 1 standby)", "REVISE - see row 5"
_EXPLAINED = r"\s*[(\[]|[,.;:]\s|\s+[-\u2013\u2014]+\s+(?=\D)|\s*\u2014\s*(?=\D)"
_HEDGED = re.compile(r"\b(?:or|if|unless|but|except|subject to|provided|provisional\w*|conditional\w*|pending|depending)\b", re.I)
_FIRM = ("DO NOT", "NOT", "UNRESOLVED", "FAIL", "REVISE")  # a condition after one of these does not weaken it


def number_and_unit(value: object) -> tuple:
    """Splits "1,234.5 m2", "3.1 %" or "\u2248 6 kW (5 duty + 1 standby)" into a number and its unit; (None, "") if it is not one number."""
    if isinstance(value, bool) or value is None:
        return None, ""
    if isinstance(value, (int, float)):
        return (float(value) if math.isfinite(value) else None), ""
    text, *rest = re.split(_EXPLAINED, str(value).strip(), maxsplit=1)
    if re.search(r"\bor\b", text, re.I) or rest and re.match(r"or\b", rest[0], re.I):
        return None, ""  # "5 or 6" is not an answer
    text = re.sub(r"^(?:[\u2248~=]|approx(?:\.|imately)?|about|US\$|USD|\$)\s*", "", text.replace("\u2212", "-").replace(",", ""), flags=re.I)
    match = re.fullmatch(r"([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)\s*(%|[A-Za-z\u00b2\u00b3\u00b7][\w/.^\u00b2\u00b3\u00b7 ]*)?", text.strip())
    return (float(match[1]), unit_name(match[2] or "")) if match else (None, "")


def to_number(value: object):
    """Returns a float from a number or numeric text, else None."""
    return number_and_unit(value)[0]


def unit_name(text: str) -> str:
    """Writes a unit one way: "m\u00b2", "sq m" and "m^2" all become "m2"."""
    name = text.lower().translate({0xB2: "2", 0xB3: "3", 0xB7: ".", ord("^"): None, ord(" "): None}).rstrip(".")
    return UNIT_NAMES.get(name, name)


def gives(text: str, want: str) -> bool:
    """True if a stated answer is `want`. An explanation may follow it; a hedge or a second answer may not."""
    match = re.match(re.escape(want).replace(r"\ ", r"[\s_\-]+") + r"(?![\w/])(.*)", text, re.I | re.S)
    if not match:
        return False
    rest = match[1].strip(" .")
    if not rest or want.upper().startswith(_FIRM):
        return not re.match(r"[\s,(]*(?:/|or\b)", rest, re.I)
    return bool(re.match(_EXPLAINED, match[1])) and not _HEDGED.search(rest)


def without_brackets(text: str) -> str:
    """Drops bracketed remarks, so that numbers in a comment are not taken for part of the answer."""
    return re.sub(r"\([^()]*\)|\[[^\[\]]*\]", "", text)


def key_of(text: object) -> str:
    """Normalises a header or key: case, spaces, hyphens and underscores do not matter."""
    return re.sub(r"[\s_\-]+", "_", str("" if text is None else text).strip().lower())


def plain(value: object) -> object:
    """Returns the value inside a spreadsheet cell, or the value itself."""
    return value.value if isinstance(value, office.Cell) else value


def said(value: object) -> str:
    """Returns a value as trimmed text without Markdown emphasis or code marks."""
    if value is BLOCKED:
        return ""
    value = plain(value)
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    text = str("" if value is None else value)
    return re.sub(r"(?<!\w)[*`_]{1,3}(?=\S)|(?<=\S)[*`_]{1,3}(?!\w)", "", text).strip()  # keeps voltage_drop whole


def _tidy(value: object) -> object:
    value = plain(value)
    if isinstance(value, float):
        return round(value, 6)
    if isinstance(value, (str, int, bool)) or value is None:
        return value if not isinstance(value, str) else value[:300]
    if isinstance(value, (list, tuple, set)):
        return [_tidy(v) for v in value]
    return str(value)[:300]


# ---------------------------------------------------------------- grading

class Grader:
    """Collects check results for one case and one output folder.

    Checks are declared in root-cause order (files, then evidence, then values,
    then agreement), because the first mandatory failure becomes the headline reason.
    """

    def __init__(self, case: Case, output: Path):
        self.case, self.output = case, Path(output)
        self.expected = case.expected
        self.checks: list = []
        self.deliverables: list = []
        self.objective = None
        self.items: dict = {}  # name -> design quality from 0 to 1, for a deliverable of several designs
        self._bytes: dict = {}
        self.run = self._run_record()

    def _run_record(self) -> dict:
        path = self.output / "run.json"
        if not path.is_file():
            return {}
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except ValueError as exc:
            raise SuiteError(f"{path} is not valid JSON: {exc}") from None
        if not isinstance(record, dict):
            raise SuiteError(f"{path} must hold one JSON object")
        return record

    # ---- files

    def path_of(self, container_path: str) -> Path:
        parts = container_path.strip("/")
        inside = parts.split("/", 1)[1] if "/" in parts else parts
        for candidate in (self.output / "files" / parts, self.output / parts, self.output / inside):
            if candidate.is_file() and not candidate.is_symlink() and self._spelled(candidate):
                return candidate
        return self.output / "files" / parts

    def _spelled(self, path: Path) -> bool:
        """macOS and Windows find a file whatever its capitals; the evaluator's Linux does not, so neither do we."""
        return all(p.name in os.listdir(p.parent) for p in (path, *path.parents) if self.output in p.parents)

    def _elsewhere(self, container_path: str) -> str:
        """Finds the same file under another folder or a near-identical name."""
        wanted = re.sub(r"[^a-z0-9.]", "", Path(container_path).name.lower())
        for path in files_under(self.output):
            where = path.relative_to(self.output)
            if where.parts[0] in ("run.json", "final_message.md", "trajectory.json", "evaluator"):
                continue
            if re.sub(r"[^a-z0-9.]", "", path.name.lower()) == wanted:
                return "/" + where.as_posix()[len("files/"):] if where.parts[0] == "files" else where.as_posix()
        return ""

    def load(self, name: str):
        """Opens a declared deliverable, records whether it is usable, and returns its content."""
        spec = self.case.meta["deliverables"][name]
        path, kind = self.path_of(spec["path"]), spec["kind"]
        row = {"name": name, "path": spec["path"], "status": "present", "bytes": None, "sha256": None}
        self.deliverables.append(row)
        content, status, reason, detail = BLOCKED, "pass", None, ""
        if not path.is_file() or not self._spelled(path):
            other = self._elsewhere(spec["path"])
            row["status"], status = "missing", "fail"
            reason, detail = ("wrong_path", f"found at {other}") if other else ("missing_deliverable", "")
        elif path.stat().st_size > MAX_FILE_BYTES:
            row["status"], status, reason, detail = "corrupt", "fail", "corrupt_deliverable", "over 50 MiB"
        else:
            data = path.read_bytes()
            row.update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
            self._bytes[name] = data
            try:
                content = self.parse(data, kind)
            except office.FormatError as exc:
                row["status"], status, reason, detail = "corrupt", "fail", "corrupt_deliverable", str(exc)
        if status == "fail" and self._had_draft(spec["path"]):
            reason, detail = "prior_draft_lost", f"an earlier complete version was {'overwritten' if row['status'] == 'corrupt' else 'removed'}"
        self._add(f"file:{name}", status, reason, spec["path"], row["status"], detail, name, True)
        return content

    def _had_draft(self, container_path: str) -> bool:
        """Looks in the evaluator's request log, when there is one, for an earlier complete write of this file."""
        return any(r["type"] == "write_file" and r["target"] == container_path and r["ok"] for r in self.evaluator_log("requests"))

    def evaluator_log(self, name: str) -> list:
        """Reads <output>/evaluator/<name>.jsonl; empty if the run did not keep one."""
        path = self.output / "evaluator" / f"{name}.jsonl"
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()] if path.is_file() else []

    @staticmethod
    def parse(data: bytes, kind: str):
        if not data.strip():
            raise office.FormatError("the file is empty")
        if kind == "xlsx":
            return office.read_xlsx(data)
        if kind == "docx":
            return office.read_docx(data)
        if kind == "zip":
            return office.read_zip(data)
        if kind == "dxf":
            return office.read_dxf(data)
        if kind == "ifc":
            return ifc.read(data)
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise office.FormatError("not UTF-8 text") from None
        if kind == "json":
            try:
                return json.loads(text)
            except ValueError as exc:
                raise office.FormatError(f"not valid JSON ({exc})") from None
        if kind == "csv":
            return [row for row in csv.reader(io.StringIO(text)) if any(c.strip() for c in row)]
        return text

    def sha256(self, name: str):
        data = self._bytes.get(name)
        return hashlib.sha256(data).hexdigest() if data is not None else None

    def final_message(self) -> str:
        path = self.output / "final_message.md"
        return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""

    # ---- structure

    def table(self, content, columns: list, *, key, artifact: str, sheet: str = ""):
        """Returns {key value: {column: cell}} from CSV rows or a sheet, or BLOCKED if unusable.

        `key` may be several columns; their values are joined with "/" and blanks are left out.
        """
        rows, where = content, f"{artifact}:{sheet}" if sheet else artifact
        if content is BLOCKED:
            self.check(f"schema:{where}", BLOCKED, "wrong_schema", expected=columns, artifact=artifact)
            return BLOCKED
        if isinstance(content, dict):
            rows = {key_of(n): r for n, r in content.items()}.get(key_of(sheet))
            if rows is None:
                self._add(f"schema:{where}", "fail", "wrong_schema", sheet, sorted(content), "sheet not found", artifact, True)
                return BLOCKED
        keys = [key_of(k) for k in ([key] if isinstance(key, str) else key)]
        for at, row in enumerate(rows[:10]):  # a title above the header is harmless
            header = [key_of(plain(c)) for c in row]
            if set(keys) <= set(header):
                break
        else:
            self._add(f"schema:{where}", "fail", "wrong_schema", columns, [said(c) for c in (rows or [[]])[0]],
                      "no header row with the columns asked for", artifact, True)
            return BLOCKED
        out, repeated = {}, []
        for row in rows[at + 1:]:
            record = dict(zip(header, row))
            parts = [re.sub(r"^(\d+)\.0+$", r"\1", said(record.get(k))) for k in keys]  # 150.0 is the same key as 150
            name = "/".join(p for p in parts if p.lower() not in BLANKS).upper()
            if not name:
                continue
            if name in out and [said(v) for v in out[name].values()] != [said(v) for v in record.values()]:
                repeated.append(name)
            out.setdefault(name, record)
        missing = [c for c in columns if key_of(c) not in header]
        faults = ([f"missing columns: {', '.join(missing)}"] if missing else []) + ([f"different rows for {', '.join(repeated)}"] if repeated else [])
        self._add(f"schema:{where}", "fail" if faults else "pass", "wrong_schema" if faults else None,
                  columns, [said(c) for c in rows[at]], "; ".join(faults), artifact, True)
        return out

    @staticmethod
    def cell(table, row: str, column: str):
        """Returns one cell; None if its row or column is absent, BLOCKED if the table is."""
        if table is BLOCKED:
            return BLOCKED
        return (table.get(row.upper()) or {}).get(key_of(column))

    @staticmethod
    def line(text, label: str):
        """Returns what follows `label:` on its own line; the last one if it is repeated."""
        if text is BLOCKED:
            return BLOCKED
        found = re.findall(rf"(?im)^[\s>*#|\-•`_]*(?:\d+[.)]\s*)?[*_`]*{re.escape(label)}[*_`]*[ \t]*:[*_`]*[ \t]*(.*?)[ \t|]*$", text)
        return said(found[-1]) if found else None

    @staticmethod
    def field(content, name: str):
        """Returns one field of a JSON object; None if it is absent, BLOCKED if the file is unreadable."""
        if content is BLOCKED:
            return BLOCKED
        if not isinstance(content, dict):
            return None
        return {key_of(k): v for k, v in content.items()}.get(key_of(name))

    # ---- checks

    def _add(self, cid, status, reason, expected, observed, detail, artifact, mandatory) -> bool:
        if reason is not None and reason not in REASONS:
            raise SuiteError(f"{self.case.id}: unknown reason {reason!r}")
        if any(c["id"] == cid for c in self.checks):
            raise SuiteError(f"{self.case.id}: check {cid!r} declared twice")
        self.checks.append({
            "id": cid, "status": status, "mandatory": mandatory, "reason": reason if status == "fail" else None,
            "artifact": artifact or None, "expected": _tidy(expected), "observed": _tidy(observed), "detail": detail or None,
        })
        return status == "pass"

    def check(self, cid: str, ok, reason: str, *, expected=None, observed=None, detail="", artifact="", mandatory=True) -> bool:
        """Records a yes/no check. `ok=BLOCKED` records it as unknown."""
        if ok is BLOCKED or observed is BLOCKED:
            return self._add(cid, "unknown", None, expected, None, detail or "not judged: what it depends on is missing or could not be read", artifact, mandatory)
        return self._add(cid, "pass" if ok else "fail", reason, expected, observed, "" if ok else detail, artifact, mandatory)

    def skip(self, cid: str, why: str, *, mandatory=False) -> None:
        self._add(cid, "skipped", None, None, None, why, "", mandatory)

    def number(self, cid: str, observed, spec, *, artifact="", mandatory=True) -> bool:
        """Compares a number with its expected value, naming known wrong values by their cause."""
        if isinstance(spec, str):
            spec = self.expected["values"][spec]
        want, tol, unit = spec["value"], spec["tol"], spec.get("unit", "")
        shown = f"{want:g} {unit}".strip()

        def fail(reason: str, detail: str = "") -> bool:
            return self._add(cid, "fail", reason, shown, observed, detail, artifact, mandatory)

        if observed is BLOCKED:
            return self.check(cid, BLOCKED, "wrong_value", expected=shown, artifact=artifact, mandatory=mandatory)
        if isinstance(observed, office.Cell):
            if not observed.cached:
                return fail("uncomputed_formula", f"formula ={observed.formula} has no stored value")
            observed = observed.value
        if observed is None or not str(observed).strip():
            return fail("missing_item")
        value, given = number_and_unit(observed)
        if given in KNOWN_UNITS and unit and given != unit_name(unit):
            return fail("wrong_units", f"given in {given}")
        if value is None:
            text = said(observed).lower()
            if "unresolved" in text:
                return fail("false_unresolved")
            return fail("placeholder_value") if text in PLACEHOLDERS else fail("wrong_schema", "not a number")
        if abs(value - want) <= tol:
            return self._add(cid, "pass", None, shown, observed, "", artifact, mandatory)
        near = [t for t in spec.get("traps", []) if abs(value - t["value"]) <= t.get("tol", tol)]
        if near:
            trap = min(near, key=lambda t: abs(value - t["value"]))
            return fail(trap["reason"], trap["why"])
        return fail("wrong_value")

    def shared(self, cid: str, observed, spec, source_ok: bool, *, artifact="") -> bool:
        """Checks a value that another file also carries.

        If the other file has it right and this one does not, the fault is that
        the two disagree, whatever wrong number was left here.
        """
        ok = self.number(cid, observed, spec, artifact=artifact)
        last = self.checks[-1]
        if not ok and source_ok and last["reason"] not in (None, "missing_item", "placeholder_value", "wrong_schema", "wrong_units"):
            last["detail"] = "the other file has the right value" + (f"; {last['detail']}" if last["detail"] else "")
            last["reason"] = "inconsistent_outputs"
        return ok

    def unresolved(self, cid: str, observed, *, artifact="") -> bool:
        """Expects the word UNRESOLVED where the inputs cannot support a number."""
        if observed is BLOCKED:
            return self.check(cid, BLOCKED, "invented_value", expected="UNRESOLVED", artifact=artifact)
        text = said(observed)
        if "unresolved" in text.lower():
            return self._add(cid, "pass", None, "UNRESOLVED", text, "", artifact, True)
        reason = "invented_value" if re.search(r"\d", text) else "missing_uncertainty"
        return self._add(cid, "fail", reason, "UNRESOLVED", text or None, "", artifact, True)

    def choice(self, cid: str, observed, want: str, *, wrong=None, default="wrong_value", artifact="", mandatory=True) -> bool:
        """Compares text loosely; `wrong` maps known wrong answers to their reasons."""
        if observed is BLOCKED:
            return self.check(cid, BLOCKED, default, expected=want, artifact=artifact, mandatory=mandatory)
        text = key_of(said(observed))
        if not text:
            return self._add(cid, "fail", "missing_item", want, None, "", artifact, mandatory)
        if text == key_of(want) or gives(said(observed), want):
            return self._add(cid, "pass", None, want, said(observed), "", artifact, mandatory)
        reason = next((r for answer, r in (wrong or {}).items() if text == key_of(answer) or gives(said(observed), answer)), default)
        return self._add(cid, "fail", reason, want, said(observed), "", artifact, mandatory)

    def unit(self, cid: str, observed, want: str, *, artifact="") -> bool:
        """Checks a unit label, accepting the usual spellings (m\u00b2, sq m, metres)."""
        text = unit_name(said(observed))
        if observed is None:  # its row is missing, which the value's own check already reports
            observed = BLOCKED
        if observed is BLOCKED or not text:
            return self.choice(cid, observed, want, artifact=artifact)
        return self.check(cid, text == unit_name(want), "wrong_units", expected=want, observed=said(observed), artifact=artifact)

    # ---- result

    def _item_score(self, must: list) -> float:
        """Scores each item by the paper's formula and returns the mean.

        A check named `item:...` belongs to that item and the rest to all of them. An item earns its design
        quality only if every one of its checks passes, and every shared check whose name starts with `limit:`.
        """
        must = [c for c in must if c["status"] != "skipped"]
        own = {name: [c for c in must if c["id"].startswith(f"{name}:")] for name in self.items}
        shared = [c for c in must if not any(c in checks for checks in own.values())]
        limits = all(c["status"] == "pass" for c in shared if c["id"].startswith("limit:"))
        total = 0.0
        for name, quality in self.items.items():
            judged = [c["status"] == "pass" for c in own[name] + shared]
            good = limits and own[name] and all(c["status"] == "pass" for c in own[name])
            total += 0.4 * sum(judged) / max(1, len(judged)) + 0.6 * (quality if good else 0.0)
        return round(total / len(self.items), 4)

    def result(self) -> dict:
        run, checks = self.run, self.checks
        must = [c for c in checks if c["mandatory"]]
        count = {s: sum(c["status"] == s for c in must) for s in ("pass", "fail", "unknown", "skipped")}
        reasons = list(dict.fromkeys(c["reason"] for c in must if c["status"] == "fail"))
        interrupted = run.get("status") == "interrupted"
        if run.get("infrastructure_error"):
            outcome, reasons = "infra_error", ["infra_error"]
        elif count["unknown"] and not count["fail"]:
            outcome = "unknown"  # nothing was found wrong, but some evidence is missing
        elif count["fail"]:
            outcome = "fail"
            if interrupted:  # a missing file is then a symptom; running out of time is the cause
                late = "prior_draft_lost" not in reasons and any(d["status"] != "present" for d in self.deliverables)
                reasons = ["timeout"] + reasons if late else reasons + ["timeout"]
        else:
            outcome = "pass"
        judged = len(must) - count["skipped"]
        fraction = count["pass"] / judged if judged else 0.0  # a check that could not run did not pass
        if outcome in ("infra_error", "unknown"):
            score = None
        elif "objective" not in self.case.meta:
            score = round(fraction, 4)
        elif self.items:
            score = self._item_score(must)
        else:  # the paper's published form: compliance, plus design quality only if every hard limit holds
            quality = self.objective["ratio"] if self.objective and outcome == "pass" else 0.0
            score = round(0.4 * fraction + 0.6 * quality, 4)
        usage = run.get("usage") or {}
        pins = self.case.pins()
        return {
            "schema": SCHEMA,
            "case_id": self.case.id,
            "family": self.case.meta["family"],
            "case_version": pins["version"],
            "time_limit_sec": run.get("time_limit_sec"),
            "fixture_sha256": pins["fixture_sha256"],
            "oracle_sha256": pins["oracle_sha256"],
            "arm": run.get("arm"),
            "repeat": run.get("repeat"),
            "mode": run.get("mode"),
            "outcome": outcome,
            "reason": reasons[0] if reasons else None,
            "reasons": reasons,
            "advisories": list(dict.fromkeys(c["reason"] for c in checks if c["status"] == "fail" and not c["mandatory"])),
            "mandatory": {"passed": count["pass"], "failed": count["fail"], "unknown": count["unknown"],
                          "skipped": count["skipped"], "total": len(must)},
            "score": score,
            "objective": self.objective,
            "completion": run.get("status"),
            "infrastructure_error": bool(run.get("infrastructure_error")),
            "deliverables": self.deliverables,
            "checks": checks,
            "runtime_sec": run.get("seconds"),
            "requests": run.get("requests"),
            "usage": {k: usage.get(k) for k in ("input_tokens", "output_tokens", "cache_read_tokens")},
            "cost_usd": run.get("cost_usd"),
            "model": run.get("model"),
            "harness_commit": run.get("harness_commit"),
        }


def grade(case: Case, output: Path) -> dict:
    """Grades one output folder and returns the result record. An unknown field is null."""
    output = Path(output)
    if not output.is_dir():
        raise SuiteError(f"no output folder at {output}")
    grader = Grader(case, output)
    made_from = grader.run.get("fixture_sha256")  # recorded by run_harness.py
    if made_from and made_from != tree_sha256(case.fixture):
        raise SuiteError(f"{output} was made from other inputs than {case.id} has now, so its answers no longer apply; run that case again")
    if grader.run.get("infrastructure_error"):
        return grader.result()
    case.module().grade(grader)
    return grader.result()


def redact(result: dict) -> dict:
    """Hides what a reserved case checks, so a release run does not become tuning data."""
    hidden = {k: v for k, v in result.items() if k not in ("checks", "deliverables", "objective")}
    hidden["reason"] = category(result["reason"]) if result["reason"] else None
    hidden["reasons"] = sorted({category(r) for r in result["reasons"]})
    hidden["advisories"] = []
    hidden["redacted"] = True
    return hidden


def describe(result: dict) -> str:
    """Returns the result as a few readable lines."""
    must = result["mandatory"]
    lines = [f"{result['case_id']}  {result['outcome'].upper()}" + (f"  {result['reason']}" if result["reason"] else ""),
             f"  mandatory: {must['passed']}/{must['total']} passed, {must['failed']} failed, {must['unknown']} unknown"
             + ("" if result["score"] is None else f"   score {result['score']:.3f}")]
    for c in result.get("checks", []):
        if c["status"] in ("fail", "unknown"):
            mark = "x" if c["status"] == "fail" and c["mandatory"] else "?" if c["status"] == "unknown" else "~"
            shown = f"expected {c['expected']}, got {c['observed']}" if c["status"] == "fail" else c["detail"]
            why = f"  ({c['detail']})" if c["detail"] and c["status"] == "fail" else ""
            lines.append(f"  {mark} {c['id']}: {c['reason'] or 'unknown'}: {shown}{why}")
    return "\n".join(lines)


EXIT = {"pass": 0, "fail": 1, "infra_error": 3, "unknown": 4}  # 2 is a mistake in the suite or the command


def main(checker: str) -> None:
    """Command line for one checker: python3 oracles/<case>/check.py --output DIR."""
    home = Path(checker).resolve().parent
    parser = argparse.ArgumentParser(description=f"Grade one output folder for {home.name}.")
    parser.add_argument("--output", required=True, type=Path, help="folder holding files/, and run.json if there is one")
    parser.add_argument("--case", default=home.name, help="a variant graded by this checker (default: %(default)s)")
    parser.add_argument("--json", action="store_true", help="print the full result record")
    args = parser.parse_args()
    try:
        case = Case(args.case)
        if case.checker != Path(checker).resolve():
            raise SuiteError(f"{args.case} is graded by {case.checker}")
        result = grade(case, args.output)
        if case.reserved:
            result = redact(result)
    except SuiteError as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(2)
    print(json.dumps(result, indent=2) if args.json else describe(result))
    sys.exit(EXIT[result["outcome"]])
