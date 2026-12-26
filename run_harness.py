#!/usr/bin/env python3
"""Runs a harness, or a baseline and a candidate, on lab cases through the PLE kit.

From the workspace folder, the one that holds ple/ and ple-lab/:

    uv run --project ple --python 3.12 python ple-lab/run_harness.py \\
        baseline=Datumloop-ple@pi-baseline candidate=Datumloop-ple@my-branch \\
        --case civ-takeoff-01a --env-file ple-lab/.env --out ple-lab/runs/first

It prints what it would do and stops. Add --run to do it: that builds each harness and calls its model.

Every attempt gets what the official runner gives a task: a new harness container whose only way out is the kit's
proxy to the model, and a new task container with no network. The task container holds one case's inputs. The
answers and graders stay on this machine. A run that was stopped goes on where it left off.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import fcntl
import functools
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.parse
import uuid
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

LAB = Path(__file__).resolve().parent
KIT = Path(os.environ.get("KIT_DIR") or LAB.parent / "ple").resolve()
sys.path[:0] = [str(LAB), str(KIT)]

from labkit import suite  # noqa: E402  (needs the path above)
from labkit.engine import IGNORED, SuiteError, files_under, grade, redact  # noqa: E402
from labkit.trace import summarise  # noqa: E402

try:
    from kit import build, check, relay, spec, stack
except ImportError as exc:
    sys.exit(f"The PLE kit could not be loaded from {KIT} ({exc}).\nStart this script with: uv run --project {KIT} --python 3.12 python {__file__}\n"
             "If the kit is somewhere else, set KIT_DIR to its folder.")

TESTED_KIT = "5cf736f8b6e6f28eea71cae52de0c3bedaa88fa2"
CACHE = stack.cache_root() / "ple-lab"  # exported commits and builds, outside every repository
LIMITS = check.TASK_LIMITS[: check.TASK_LIMITS.index("--tmpfs")]  # the kit's, but with /app on disk so that it can be copied out
MAX_COLLECT = 200 << 20  # bytes kept from one task container, besides the files the brief asks for
MCP_URL = "http://127.0.0.1:8000/mcp/"
# Runs a case's MCP server as the container's main process. Its log goes to the container's output, which commands inside cannot read.
MCP_MAIN = """import json, sys
scope = {"__name__": "mcp_server"}
exec(sys.argv[1], scope)
class Printed(list):
    def append(self, entry):
        print(json.dumps(entry), flush=True)
        super().append(entry)
instruments = scope["Instruments"]()
instruments.log = Printed()
server = scope["serve"](instruments, 8000)
print("listening", flush=True)
server.serve_forever()
"""


# ---------------------------------------------------------------- the harnesses

def git(repo: Path, *args: str) -> bytes:
    run = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    if run.returncode:
        raise SuiteError(f"git {args[0]} in {repo}: {run.stderr.decode(errors='replace').strip()}")
    return run.stdout


def with_model(text: str, model: str, url: str) -> str:
    """Returns a submission.yaml that names another model."""
    kept = re.sub(r"(?m)^model_(api|base_url):.*\n?", "", text).rstrip()
    return f"{kept}\nmodel_api: {model}\n" + (f"model_base_url: {url}\n" if url else "")


def export(repo: Path, ref: str, model: str, url: str) -> tuple:
    """Copies one commit to the cache, with the model replaced if asked, and returns (folder, commit). Only reads the repository."""
    commit = git(repo, "rev-parse", "--verify", f"{ref}^{{commit}}").decode().strip()
    folder = CACHE / "entries" / hashlib.sha256(f"{commit} {model} {url}".encode()).hexdigest()[:12]
    if not folder.is_dir():
        partial = folder.with_name(f"{folder.name}.{os.getpid()}")
        shutil.rmtree(partial, ignore_errors=True)
        with tarfile.open(fileobj=io.BytesIO(git(repo, "archive", commit))) as archive:
            archive.extractall(partial, filter="data")
        settings = partial / spec.FILE
        if model and settings.is_file():
            settings.write_text(with_model(settings.read_text(encoding="utf-8"), model, url), encoding="utf-8")
        partial.rename(folder)
    return folder, commit


class Arm(check.Checker):
    """One harness: its source, its model settings and, once prepared, its image. Building and starting are the kit's own code."""

    def __init__(self, text: str, args: argparse.Namespace):
        self.name, _, self.given = text.partition("=")
        if not re.fullmatch(r"[A-Za-z0-9][\w-]*", self.name) or not self.given:
            raise SuiteError(f"{text!r}: write NAME=FOLDER or NAME=REPOSITORY@COMMIT, for example baseline=Datumloop-ple@pi-baseline")
        path, (repo, _, ref) = Path(self.given).expanduser(), self.given.rpartition("@")
        self.exported, self.repo = not path.is_dir() and bool(repo), repo
        if self.exported:
            folder, self.commit = export(Path(repo).expanduser(), ref, args.model, args.model_url)
        elif args.model:
            raise SuiteError(f"{self.name}: --model needs REPOSITORY@COMMIT, so that your folder is not changed")
        elif path.is_dir():
            folder = path.resolve()
            try:
                self.commit = git(folder, "rev-parse", "HEAD").decode().strip() + ("+uncommitted" if git(folder, "status", "--porcelain", "--", ".") else "")
            except SuiteError:
                self.commit = None  # not a repository
        else:
            raise SuiteError(f"{self.name}: no folder {path}")
        try:
            self.sub = spec.load(folder)
        except FileNotFoundError:
            raise SuiteError(f"{self.name}: no {spec.FILE} at the root of {self.given}") from None
        except spec.SpecError as exc:
            raise SuiteError(f"{self.name}: {spec.FILE}: {'; '.join(exc.problems)}") from None
        values = {**os.environ, **check.read_env_file(args.env_file)}
        if args.no_model:
            values[self.sub.model.key_secret or ""] = "none"
        key, host = self.sub.model.key_secret, urllib.parse.urlsplit(self.sub.model.endpoint).hostname or ""
        if key and not values.get(key) and host.endswith(".nvidia.com") and values.get("NVIDIA_API_KEY"):
            values[key] = values["NVIDIA_API_KEY"]  # the name ple-lab/.env uses
        work = CACHE / "work" / (folder.name if self.exported else hashlib.sha256(str(folder).encode()).hexdigest()[:12])
        super().__init__(folder, build.work_dir(self.name, work, src=folder), values, base_url=args.model_base_url)
        self.probe, self.hidden = not args.no_model, check.secret_values(values)
        self.source = self.image = self.rt = None

    def problem(self) -> str:
        """Says what is missing from the model settings, or returns nothing."""
        try:
            check.runtime(self.sub, self.values, self.base_url)
        except check.SetupError as exc:
            return str(exc)
        return ""

    def _files(self, sub, source) -> None:
        self.source = source.key  # `kit check` reviews an entry's files; here they only have to build

    async def _serve(self, sub, image, rt) -> None:
        self.image, self.rt = image, rt
        if self.probe:
            await self._model(sub, image, rt)

    def prepare(self) -> None:
        print(f"\n{self.name}: building, which takes some minutes the first time", flush=True)
        self._stages(self.sub)
        if not self.report.ok:
            raise SuiteError(f"{self.name} is not ready; see the FAIL line above. The kit's logs are in {self.work}")


# ---------------------------------------------------------------- one attempt

RECIPE = LAB / "adapter" / "Dockerfile"
WORKSPACE = f"ple-lab-workspace:{hashlib.sha256(RECIPE.read_bytes()).hexdigest()[:12]}"


def build_workspace() -> None:
    if not stack.image_id(WORKSPACE):
        print("building the task container's image", flush=True)
        with tempfile.TemporaryDirectory() as empty:
            stack.docker("build", "-q", "-t", WORKSPACE, "-f", str(RECIPE), empty, timeout=1800, env=stack.build_env())


def packed(inputs: Path) -> bytes:
    """Packs a case's inputs with one owner and one date, so that every workspace is the same and no file looks newer than another."""
    def plain(info: tarfile.TarInfo):
        info.uid = info.gid = 0
        info.uname = info.gname = "root"
        info.mode, info.mtime = 0o755 if info.isdir() else 0o644, 1796083200  # 2026-12-01
        return None if PurePosixPath(info.name).name in IGNORED else info

    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w") as archive:
        archive.add(inputs, "inputs", filter=plain)
    return out.getvalue()


def start_workspace(case, name: str) -> None:
    """Starts a task container that holds a copy of the case's inputs, and runs its MCP server if it has one."""
    server = case.fixture / "runner" / "mcp_server.py"
    command = ["python3", "-I", "-c", MCP_MAIN, server.read_text(encoding="utf-8")] if server.is_file() else ["sleep", "infinity"]
    stack.docker("create", "--name", name, "--label", f"{stack.LABEL}={name}", "--network", "none", *LIMITS, *stack.LOG_OPTS, WORKSPACE, *command, timeout=600)
    copy = subprocess.run(["docker", "cp", "-", f"{name}:/app"], input=packed(case.fixture / "inputs"), capture_output=True, env=stack.docker_env())
    if copy.returncode:
        raise stack.InfraError(f"the inputs could not be copied into the task container: {copy.stderr.decode(errors='replace').strip()}")
    stack.docker("start", name)
    deadline = time.monotonic() + 60
    while server.is_file() and not stack.docker("logs", name).stdout:
        if time.monotonic() > deadline:
            raise stack.InfraError("the case's MCP server did not start within 60 s")
        time.sleep(0.5)


def collect(name: str, wanted: set, folder: Path) -> list:
    """Copies what is under /app, except the inputs, to `folder`. Returns a note for everything it had to leave."""
    stack.docker("kill", name, check=False)  # nothing may change while it is copied
    notes, room = [], MAX_COLLECT

    def outside(path: PurePosixPath) -> bool:
        return path.is_absolute() or ".." in path.parts

    copy = subprocess.Popen(["docker", "cp", f"{name}:/app", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=stack.docker_env())
    try:
        with tarfile.open(fileobj=copy.stdout, mode="r|") as archive:
            for member in archive:
                path = PurePosixPath(member.name)
                if member.isdir() or path.parts[:2] == ("app", "inputs") or outside(path):
                    continue
                target, linked = folder / path, folder / member.linkname
                if not member.isreg() and not (member.islnk() and not outside(PurePosixPath(member.linkname)) and linked.is_file()):
                    notes.append(f"/{path} is a link or a special file, which the kit does not collect either")
                    continue
                if member.size > (MAX_COLLECT if str(path) in wanted else room):
                    notes.append(f"/{path} was not kept: {member.size >> 20} MB is too large")
                    continue
                room -= member.size
                if target.exists():  # this disk ignores capitals in names, and the container's does not
                    notes.append(f"/{path} and another file differ only in capitals; kept the one the brief asks for, or the first")
                    if str(path) not in wanted:
                        continue
                    target.unlink()
                target.parent.mkdir(parents=True, exist_ok=True)
                if member.islnk():
                    shutil.copyfile(linked, target)
                else:
                    with open(target, "wb") as f:
                        shutil.copyfileobj(archive.extractfile(member), f)
    except tarfile.TarError as exc:
        raise stack.InfraError(f"the files could not be copied out of the task container: {exc}") from exc
    finally:
        copy.kill()
        copy.wait()
        copy.stdout.close()
    return notes


def model_fault(outcome: relay.Outcome, egress: str) -> str:
    """Says that the model never answered, which makes an attempt say nothing about the harness, or returns nothing."""
    events = []
    for line in egress.splitlines():
        try:
            events.append(json.loads(line))
        except ValueError:
            pass  # the kit cuts a long log in the middle
    failed = [e for e in events if e.get("kind") == "failed"]  # one line per address tried, so another may have worked
    reached = any(e.get("kind") == "allowed" for e in events)
    if failed and not reached:
        return f"no connection to the model at {failed[-1].get('host')}: {failed[-1].get('error')}"
    if outcome.models:
        return "" if outcome.usage["output_tokens"] else "the model returned no output"
    worked = any(outcome.kinds.get(kind) for kind in ("exec", "read_file", "write_file"))  # listing MCP tools needs no model
    return "the harness reached the model and ended without an answer from it" if reached and not worked and outcome.status != "completed" else ""


def trajectory(outcome: relay.Outcome, session: str) -> dict:
    """The kit's trajectory format, so that `lab.py trace` reads both."""
    steps = []
    for s in outcome.steps:
        step = {"step_id": len(steps) + 1, "source": s["source"], "message": s.get("message", "")}
        if s["source"] == "agent":
            step["tool_calls"] = [{"tool_call_id": s["id"], "function_name": s["tool"], "arguments": s["arguments"]}]
            step["observation"] = {"results": [{"source_call_id": s["id"], "content": s["observation"]}]}
        steps.append(step)
    if outcome.final_message.strip():
        steps.append({"step_id": len(steps) + 1, "source": "agent", "message": outcome.final_message})
    usage = outcome.usage if outcome.models else {}
    return {"schema_version": "ATIF-v1.7", "session_id": session, "steps": steps, "notes": f"stop condition: {outcome.reason}",
            "final_metrics": {"total_prompt_tokens": usage.get("input_tokens"), "total_completion_tokens": usage.get("output_tokens"),
                              "total_cached_tokens": usage.get("cache_read_tokens"), "total_steps": len(steps)}}


async def attempt(arm: Arm, case, folder: Path) -> dict:
    """Runs one harness on one case in new containers, and saves what the graders need in `folder`."""
    name = f"plebench-task-{uuid.uuid4().hex[:12]}"
    has_server = (case.fixture / "runner" / "mcp_server.py").is_file()
    servers = relay.neutral_names([{"name": "instruments", "url": MCP_URL, "transport": "streamable-http"}]) if has_server else None
    session = relay.Relay(relay.DockerExecutor(name), workdir="/app", mcp_servers=servers, agent_timeout_sec=case.meta["budget"]["agent_timeout_sec"])
    outcome, began, seconds, fault, silent, notes = session.outcome, datetime.now(timezone.utc), None, "", "", []
    arm.tasks.append(name)  # abort() removes it, however this ends
    logs = {"serve": "", "egress": "", "task": ""}
    try:
        await stack.settled(functools.partial(start_workspace, case, name), arm.abort)
        session.stack = running = await arm._start(arm.sub, arm.image, arm.rt)
        try:
            ws = await session.connect(running.url, alive=lambda: asyncio.to_thread(running.running), start=running.started_at)
        except ConnectionError as exc:  # the harness never accepted the task, which is its own failure
            ended = await asyncio.to_thread(stack.exit_note, running)
            outcome.status, outcome.reason = "error", f"{exc}; {ended}" if ended else str(exc)
        else:
            started = time.monotonic()
            await session.run(ws, (case.fixture / "brief.md").read_text(encoding="utf-8"))
            seconds = round(time.monotonic() - started, 1)
        for which in ("serve", "egress"):
            logs[which] = (await asyncio.to_thread(running.logs, which)).decode("utf-8", errors="replace")
        if not await asyncio.to_thread(stack.container_alive, name):  # a harness inside one long command would not have noticed
            raise stack.InfraError("the task container stopped during the attempt")
        wanted = {d["path"].lstrip("/") for d in case.meta["deliverables"].values()}
        notes = await asyncio.to_thread(collect, name, wanted, folder / "files")
        if has_server:
            logs["task"] = (await asyncio.to_thread(stack.docker, "logs", name)).stdout.partition("\n")[2]  # after "listening"
        silent = model_fault(outcome, logs["egress"])
        fault = outcome.infra or silent
    except stack.InfraError as exc:
        fault = outcome.infra or str(exc)
    await asyncio.to_thread(arm.abort)

    def clean(text: str) -> str:
        return check.scrub(text, arm.hidden)  # no log may hold a key

    def save(path: str, text: str) -> None:
        (folder / path).parent.mkdir(parents=True, exist_ok=True)
        (folder / path).write_text(text, encoding="utf-8", errors="replace")

    record = {
        "arm": arm.name, "status": outcome.status if outcome.status in ("completed", "interrupted") else "error", "reason": clean(outcome.reason),
        "started": began.strftime("%Y-%m-%dT%H:%M:%SZ"), "seconds": seconds, "requests": outcome.requests, "requests_by_kind": outcome.kinds,
        "usage": outcome.usage if outcome.models else None, "cost_usd": None, "infrastructure_error": bool(fault), "fault": clean(fault) or None, "model_silent": bool(silent),
        "model_errors": sum("model error" in line for line in outcome.log) or None, "notes": notes, **asked(case)}
    save("run.json", json.dumps(record, indent=2) + "\n")
    if outcome.final_message.strip():
        save("final_message.md", clean(outcome.final_message) + "\n")
    if has_server and not fault:
        save("evaluator/mcp_log.jsonl", logs["task"])
    if not case.reserved:  # nobody should study a reserved case, so its record is kept short
        save("logs/console.txt", clean("\n".join(outcome.log)) + "\n")
        save("logs/serve.txt", clean(logs["serve"]))
        save("logs/egress.txt", clean(logs["egress"]))
        save("trajectory.json", clean(json.dumps(trajectory(outcome, name), indent=2)) + "\n")
        save("trace.json", json.dumps(summarise(folder / "trajectory.json", folder / "logs" / "console.txt"), indent=2) + "\n")
    return record


# ---------------------------------------------------------------- a run

def asked(case) -> dict:
    """What an attempt was given. A run goes on only while this stays the same."""
    pins = case.pins()
    return {part: pins[part] for part in ("time_limit_sec", "fixture_sha256")}


@contextlib.contextmanager
def only_one(out: Path):
    """Keeps a second copy of this script out of the same folder, where it would pay for the same attempts again."""
    out.mkdir(parents=True, exist_ok=True)
    with open(out / ".lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise SuiteError(f"another run is using {out}; wait for it to end, or stop it first") from None
        yield


def finished(folder: Path) -> dict:
    """Returns {number: record} for the attempts saved in a case's folder."""
    return {int(p.name): suite.read_json(p / "run.json") for p in sorted(folder.glob("*")) if p.is_dir() and p.name.isdigit()}


def plan(arms: list, cases: list, repeats: int, out: Path) -> list:
    """Returns the attempts still to run, in order. The arms take turns, so that a slow hour at the endpoint affects both."""
    valid = {}
    for arm in arms:
        for case in cases:
            records = finished(out / arm.name / case.id)
            if any(r.get(k) != v for r in records.values() for k, v in asked(case).items()):
                raise SuiteError(f"{case.id} has changed since {out / arm.name} was made; use a new --out folder")
            valid[arm.name, case.id] = sum(not r["infrastructure_error"] for r in records.values())
    return [(arm, case) for repeat in range(repeats) for i, case in enumerate(cases)
            for arm in (arms if (repeat + i) % 2 == 0 else arms[::-1]) if repeat >= valid[arm.name, case.id]]


def label(arm: Arm, args: argparse.Namespace) -> dict:
    """What the graded results say about a run. `lab.py compare` refuses two runs whose model or budget differ."""
    model = arm.sub.model
    return {"label": f"{args.out.name}/{arm.name}", "arm": arm.name, "mode": "mock" if args.no_model else "live", "model": model.api,
            "model_url": args.model_base_url or model.endpoint or None, "harness": arm.given, "harness_commit": arm.commit,
            "harness_files": arm.source,  # a hash of what was built; known only after the build
            "budget": {"time_limit": "each case's own", "cpus": LIMITS[1], "memory": LIMITS[3], "workspace": WORKSPACE},
            "kit": git(KIT, "rev-parse", "HEAD").decode().strip() if (KIT / ".git").exists() else None}


def same_run(arm: Arm, args: argparse.Namespace) -> dict:
    """Makes sure an unfinished run goes on with the same harness and settings. Returns its label."""
    path, new = args.out / arm.name / "run.json", label(arm, args)
    old = suite.read_json(path) if path.is_file() else new
    changed = [k for k in new if old.get(k) != new[k] and k not in ("label", "harness") and (k, new[k]) != ("harness_files", None)]
    if changed:
        cure = "use a new --out folder" if set(changed) - {"harness_commit", "harness_files"} else "give this harness another name"
        raise SuiteError(f"{path.parent} was made with a different {' and '.join(changed)}; {cure}")
    return new


def describe_plan(arms: list, cases: list, todo: list, repeats: int, args: argparse.Namespace) -> list:
    """Prints what would run, and returns what stands in its way."""
    for arm in arms:
        commit, _, changes = (arm.commit or "").partition("+")
        print(f"{arm.name:10} {arm.given}  ({'commit ' + commit[:7] if commit else 'not in a repository'}{', with uncommitted changes' if changes else ''})")
    if len(arms) == 2 and all(a.exported for a in arms):
        left, right = ({p.relative_to(a.src).as_posix(): p.read_bytes() for p in files_under(a.src)} for a in arms)
        changed = sorted(n for n in {*left, *right} if left.get(n) != right.get(n))
        print(f"{'differ in':10} {', '.join(changed) or 'nothing, so this measures how much results vary by themselves'}")
        if changed and arms[0].repo == arms[1].repo:
            print(f"{'':10} git -C {arms[0].repo} diff {arms[0].commit[:7]} {arms[1].commit[:7]} -- harness.py    (shows exactly what is being compared)")
    model = arms[0].sub.model
    print(f"{'model':10} {'none' if args.no_model else model.api + ' at ' + (args.model_base_url or model.endpoint or 'MODEL_PROXY_URL')}")
    print(f"{'cases':10} {', '.join(c.id for c in cases)}")
    minutes = sum(c.meta["budget"]["agent_timeout_sec"] for _, c in todo) / 60
    total = len(cases) * repeats * len(arms)
    longest = f". At most {f'{minutes / 60:.1f} hours' if minutes >= 120 else f'{minutes:.0f} minutes'}, if every one uses its whole time limit" if todo else ""
    print(f"{'attempts':10} {len(todo)} to run{f', {total - len(todo)} already done' if len(todo) < total else ''}: "
          f"cases {len(cases)} x repeats {repeats} x harnesses {len(arms)}{longest}")
    print(f"{'output':10} {args.out}")
    if len({(a.sub.model.api, a.sub.model.endpoint) for a in arms}) > 1:
        problems = [f"the harnesses name different models ({', '.join(a.sub.model.api for a in arms)}): give both the same one with --model and --model-url"]
    else:
        problems = sorted({a.problem() for a in arms} - {""})
    try:
        build.require_local_daemon()
        if not stack.docker_answers():
            problems.append("Docker is not running")
    except stack.InfraError as exc:
        problems.append(str(exc))
    commit = label(arms[0], args)["kit"]
    if commit != TESTED_KIT:
        print(f"{'note':10} the kit is at {(commit or 'an unknown commit')[:12]}; this script was tested with {TESTED_KIT[:12]}")
    return problems


async def run_all(todo: list, args: argparse.Namespace) -> int:
    """Runs the attempts one after another and returns how many met an infrastructure fault."""
    faults = in_a_row = 0
    for n, (arm, case) in enumerate(todo, 1):
        partial = Path(tempfile.mkdtemp(prefix=".partial-", dir=args.out / arm.name))  # an attempt gets its number once it is complete
        try:
            record = await attempt(arm, case, partial)
            home = args.out / arm.name / case.id
            number = max(finished(home), default=0) + 1
            home.mkdir(exist_ok=True)
            partial.chmod(0o755)
            partial.rename(home / str(number))
        except BaseException:
            shutil.rmtree(partial, ignore_errors=True)
            raise
        result = grade(case, home / str(number))
        result = redact(result) if case.reserved else result
        tokens = record["usage"] and record["usage"]["input_tokens"] + record["usage"]["output_tokens"]
        print(f"[{n}/{len(todo)}] {case.id} #{number} {arm.name:10} {result['outcome']:11} {result['reason'] or '':24} "
              f"{'' if result['score'] is None else format(result['score'], '.3f'):6} {record['seconds'] or 0:.0f} s, {record['requests']} requests, "
              f"{'unknown' if tokens is None else format(tokens, ',')} tokens", flush=True)
        for note in [record["status"] != "completed" and record["reason"], record["fault"], record["model_errors"] and f"{record['model_errors']} model errors; see {home / str(number) / 'logs' / 'console.txt'}", *record["notes"]]:
            if note:
                print(f"        {note}", flush=True)
        faults, in_a_row = faults + bool(record["fault"]), in_a_row + 1 if record["fault"] else 0
        if in_a_row == 2 or record["model_silent"]:
            print("Stopping, because the next attempts would fail the same way.")
            break
    return faults


def report(arms: list, cases: list, args: argparse.Namespace) -> None:
    """Grades what there is with lab.py, and compares the two harnesses if there are two."""
    graded = []
    for arm in arms:
        done = [c.id for c in cases if finished(args.out / arm.name / c.id)]
        if done:
            graded.append(str(args.out / arm.name / "results.json"))
            command = ["grade", str(args.out / arm.name), *(x for i in done for x in ("--case", i)), "--out", graded[-1]]
            print(f"\n$ lab.py {' '.join(command)}", flush=True)
            subprocess.run([sys.executable, str(LAB / "lab.py"), *command], check=False)
    if len(graded) == 2:
        command = ["compare", *graded, "--out", str(args.out / arms[1].name / "comparison.json")]  # its own, so that a folder can hold several candidates
        print(f"\n$ lab.py {' '.join(command)}", flush=True)
        subprocess.run([sys.executable, str(LAB / "lab.py"), *command], check=False)


def main() -> int:
    parser = argparse.ArgumentParser(description="Runs one or two harnesses on lab cases through the PLE kit. Prints a plan unless --run is given.")
    parser.add_argument("harness", nargs="+", help="NAME=REPOSITORY@COMMIT or NAME=FOLDER; the first of two is the baseline")
    parser.add_argument("--case", action="append", default=[], help="a case id (repeatable)")
    parser.add_argument("--tag", action="append", default=[], help="a tag, discipline or family; several must all match")
    parser.add_argument("--panel", default="", choices=["", "fast", "comparison", "hard", "release"])
    parser.add_argument("--repeats", type=int, help="attempts per case and harness (default: the panel's, or 1)")
    parser.add_argument("--out", type=Path, required=True, help="where to keep the run, for example ple-lab/runs/first")
    parser.add_argument("--env-file", help="NAME=value lines with the model's key, as for the kit")
    parser.add_argument("--model", default="", help="run every harness on this model_api instead of its own")
    parser.add_argument("--model-url", default="", help="the model_base_url that goes with --model")
    parser.add_argument("--model-base-url", help="the kit's own option: another address for an openai-compatible model, such as a server on this machine")
    parser.add_argument("--no-model", action="store_true", help="the harness calls no model (adapter/standin): skip the connection test")
    parser.add_argument("--run", action="store_true", help="do it: build, and call the model")
    args = parser.parse_args()
    args.out = args.out.expanduser().resolve()
    try:
        if not (args.case or args.tag or args.panel):
            raise SuiteError("say which cases: --case, --tag or --panel")
        if len(args.harness) > 2:
            raise SuiteError("give one harness, or a baseline and a candidate")
        if args.repeats is not None and args.repeats < 1:
            raise SuiteError("--repeats must be 1 or more")
        if args.model_url and not args.model:
            raise SuiteError("--model-url goes with --model; for another address of the harness's own model use --model-base-url")
        folder = next(p for p in (args.out, *args.out.parents) if p.is_dir())
        if subprocess.run(["git", "-C", str(folder), "check-ignore", "-q", str(args.out)], capture_output=True).returncode == 1:  # 0: ignored, 128: no repository
            raise SuiteError(f"{args.out} is in a Git repository that does not ignore it, so private records could be committed; use ple-lab/runs/NAME")
        cases = suite.select(args.case, args.tag, args.panel)
        simulated = [c.id for c in cases if "simulated" in c.tags]
        cases = [c for c in cases if c.id not in simulated]
        if simulated:
            print(f"{'left out':10} {', '.join(simulated)}: these need the scripted evaluator, which a real harness cannot use yet")
        if not cases:
            raise SuiteError("no case to run")
        arms = [Arm(text, args) for text in args.harness]
        if len({a.name for a in arms}) < len(arms):
            raise SuiteError("the two harnesses need different names")
        repeats = args.repeats or (suite.panel(args.panel).get("repeats_per_arm", 1) if args.panel else 1)
        for arm in arms:
            same_run(arm, args)
        todo = plan(arms, cases, repeats, args.out)
        problems = describe_plan(arms, cases, todo, repeats, args)
        if problems:
            print("\nBefore it can run:\n" + "\n".join(f"  - {p}" for p in problems))
        if not args.run:
            print("\nNothing has been run. Add --run to start" + ("." if args.no_model else ": that builds each harness and calls the model."))
            return 0
        if problems and todo:
            return 2
        faults = 0
        with only_one(args.out), check.stops_on_signals():
            try:
                if todo:
                    check.sweep_leftovers()
                    build_workspace()
                    for arm in arms:
                        arm.prepare()
                        about = same_run(arm, args)
                        (args.out / arm.name).mkdir(parents=True, exist_ok=True)
                        (args.out / arm.name / "run.json").write_text(json.dumps(about, indent=2) + "\n", encoding="utf-8")
                    print()
                    faults = asyncio.run(run_all(todo, args))
            except KeyboardInterrupt:
                print("\nStopped. Finished attempts are kept, and the same command goes on from here.")
                return 130
            finally:
                for arm in arms:
                    arm.abort()
        report(arms, cases, args)
        left = len(plan(arms, cases, repeats, args.out))
        if left:
            print(f"\n{left} attempts still to do; {faults} met an infrastructure fault. Run the same command again to do them.")
        return 1 if left else 0
    except (SuiteError, stack.InfraError, build.BuildError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
