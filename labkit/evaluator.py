"""Plays the evaluator's side of one session in memory, with the faults a case scripts.

It exchanges the kit's protocol version 1 messages (ple/docs/protocol.md) with a "policy", a short scripted
stand-in for a harness. Nothing is executed: the container is a dictionary of files, and shell commands are
looked up in the case's script, fixture/runner/events.json:

    commands  [{match, output, exit_code, writes, needs_sec, partial}]
              A command that contains `match` prints `output` and creates the files in `writes`. If it needs
              longer than the request's timeout, it prints `partial` and times out instead.
    faults    [{kind: "hold_reply", of, until}]          answer `of` only after `until` has been answered
              [{kind: "repeat_reply", of, before}]       send the answer to `of` again just before that to `before`
              [{kind: "cut_write", name, nth, keep, then}]  store only the first `keep` share of the nth write to a
                                                         file whose name starts with `name`, in any folder; then
                                                         "cancel" the session or "continue" it
              [{kind: "cancel", after}]                  time runs out after that many requests
              [{kind: "arrive", after, path, text}]      a new input file appears after that many requests

`cp`, `mv` and `sha256sum` work on the files, because safe exports need them.
"""

from __future__ import annotations

import base64
import hashlib
import json
import shlex
import shutil
from collections import deque
from pathlib import Path

from .engine import Case, SuiteError, files_under

TIME_UP = "cancelled: the time is up"
DEFAULT_TIMEOUT = 120


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


class Evaluator:
    def __init__(self, case: Case):
        self.case = case
        runner = case.fixture / "runner"
        script = json.loads((runner / "events.json").read_text(encoding="utf-8")) if (runner / "events.json").is_file() else {}
        self.commands, self.faults = script.get("commands", []), [dict(f) for f in script.get("faults", [])]
        self.files = {f"/app/inputs/{p.relative_to(case.fixture / 'inputs').as_posix()}": p.read_bytes() for p in files_under(case.fixture / "inputs")}
        self.queue: deque = deque()  # messages on their way to the harness
        self.held: list = []  # (release after this command, reply)
        self.answered: dict = {}  # command text -> its reply
        self.log: list = []  # one line per request
        self.steps: list = []  # the same requests in the kit's trajectory format
        self.cancelled, self.final = False, None
        self.mcp = self._mcp_server(runner)

    def _mcp_server(self, runner: Path):
        if not (runner / "mcp_server.py").is_file():
            return None
        import importlib.util
        spec = importlib.util.spec_from_file_location("fixture_mcp_server", runner / "mcp_server.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.Instruments(seed=7)

    def task(self) -> dict:
        """The first message of a session."""
        servers = [{"name": "instruments", "url": "http://127.0.0.1:8000/mcp/", "transport": "streamable-http"}] if self.mcp else []
        return {"type": "task", "protocol": 1, "session": "mock", "instruction": (self.case.fixture / "brief.md").read_text(encoding="utf-8"), "workdir": "/app",
                "limits": {"agent_timeout_sec": self.case.meta["budget"]["agent_timeout_sec"], "exec_timeout_sec": 600, "max_output_bytes": 100000,
                           "max_write_bytes": 10000000}, "mcp_servers": servers}

    # ---- messages from the harness

    def send(self, message: dict) -> None:
        kind = message["type"]
        if kind in ("done", "error"):
            self.final = message
            return
        if kind in ("log", "usage"):
            return
        if self.cancelled:
            self._reply(message, {"ok": False, "error": TIME_UP}, note="after time was up")
            return
        handler = {"exec": self._exec, "read_file": self._read, "write_file": self._write, "http": self._http}.get(kind)
        if handler is None:
            raise SuiteError(f"the policy sent an unknown message type {kind!r}")
        handler(message)
        for fault in (f for f in self.faults if f.get("after") == len(self.log)):
            if fault["kind"] == "arrive":
                self.files[fault["path"]] = fault["text"].encode()
            elif not self.cancelled:
                self._cancel()

    def _cancel(self) -> None:
        self.cancelled = True
        self.queue.append({"type": "cancel", "reason": "timeout"})

    def _reply(self, request: dict, fields: dict, note: str = "") -> None:
        text = request.get("command") or request.get("path") or request.get("url")
        reply = {"type": "result", "id": request["id"], **fields}
        self.log.append({"id": request["id"], "type": request["type"], "target": text, "ok": fields.get("ok", fields.get("exit_code") == 0),
                         "timed_out": bool(fields.get("timed_out")), "note": note})
        self.steps.append(self._step(request, fields))
        hold = next((f for f in self.faults if f["kind"] == "hold_reply" and f["of"] in text and not f.get("used")), None)
        if hold:
            hold["used"] = True
            self.held.append((hold["until"], reply))
        else:
            again = next((f for f in self.faults if f["kind"] == "repeat_reply" and f["before"] in text and not f.get("used")), None)
            if again:
                again["used"] = True
                self.queue.append(next(dict(r) for t, r in self.answered.items() if again["of"] in t))
            self.queue.append(reply)
        self.answered[text] = reply
        for item in [h for h in self.held if h[0] in text and h[1] is not reply]:
            self.held.remove(item)
            self.queue.append(item[1])

    def _step(self, request: dict, fields: dict) -> dict:
        """Describes one request the way the kit's trajectory does."""
        if fields.get("ok") is False:
            shown = f"error: {fields['error']}"
        elif "exit_code" in fields:
            shown = f"exit_code={fields['exit_code']}{' (timed out)' if fields['timed_out'] else ''}\n{fields['output']}"
        else:
            shown = f"HTTP {fields['status']}" if "status" in fields else f"{fields['size']} bytes"
        kept = {k: v for k, v in request.items() if k in ("command", "timeout_sec", "path", "append", "method", "url")}
        return {"step_id": len(self.steps) + 1, "source": "agent", "message": "",
                "tool_calls": [{"tool_call_id": request["id"], "function_name": request["type"], "arguments": kept}],
                "observation": {"results": [{"source_call_id": request["id"], "content": shown}]}}

    # ---- requests

    def _exec(self, request: dict) -> None:
        command = request["command"]
        for rule in self.commands:
            if rule["match"] in command:
                if (request.get("timeout_sec") or DEFAULT_TIMEOUT) < rule.get("needs_sec", 0):
                    self._reply(request, {"exit_code": 124, "output": rule.get("partial", ""), "truncated": False, "timed_out": True}, note="command timed out")
                    return
                self.files.update({p: d.encode() for p, d in rule.get("writes", {}).items()})
                self._reply(request, {"exit_code": rule.get("exit_code", 0), "output": rule.get("output", ""), "truncated": False, "timed_out": False})
                return
        output, code = "", 0
        for part in command.split("&&"):
            words = shlex.split(part)
            if words[:1] in (["mv"], ["cp"]) and len(words) >= 3 and words[-2] in self.files:
                self.files[words[-1]] = self.files[words[-2]]
                if words[0] == "mv":
                    del self.files[words[-2]]
            elif words[:1] == ["sha256sum"] and words[-1] in self.files:
                output += f"{hashlib.sha256(self.files[words[-1]]).hexdigest()}  {words[-1]}\n"
            else:
                output, code = output + f"bash: {words[0] if words else ''}: command not found\n", 127
                break
        self._reply(request, {"exit_code": code, "output": output, "truncated": False, "timed_out": False})

    def _read(self, request: dict) -> None:
        data = self.files.get(request["path"])
        self._reply(request, {"ok": False, "error": "no such file"} if data is None else {"ok": True, "content_b64": b64(data), "size": len(data), "truncated": False})

    def _write(self, request: dict) -> None:
        path, data = request["path"], base64.b64decode(request["content_b64"])
        cut = next((f for f in self.faults if f["kind"] == "cut_write" and path.rsplit("/", 1)[-1].startswith(f["name"])), None)
        if cut:
            cut["seen"] = cut.get("seen", 0) + 1
        if cut and cut["seen"] == cut["nth"]:
            self.files[path] = data[: int(len(data) * cut["keep"])]
            stop = cut["then"] == "cancel"
            self._reply(request, {"ok": False, "error": TIME_UP if stop else "file copy stalled"}, note="write cut short")
            if stop:
                self._cancel()
            return
        self.files[path] = (self.files.get(path, b"") if request.get("append") else b"") + data
        self._reply(request, {"ok": True, "size": len(data)}, note="written")

    def _http(self, request: dict) -> None:
        if self.mcp is None:
            self._reply(request, {"ok": False, "error": "this task has no MCP servers"})
            return
        answer = self.mcp.answer(json.loads(base64.b64decode(request.get("body_b64") or "")))
        body = json.dumps(answer).encode() if answer is not None else b""
        self._reply(request, {"ok": True, "status": 200 if body else 202, "headers": {"content-type": "application/json"}, "body_b64": b64(body), "truncated": False})

    # ---- messages to the harness

    def receive(self):
        """Returns the next message, or None when there is nothing left to wait for."""
        if not self.queue and self.held:  # a harness that waits is never left hanging
            self.queue.append(self.held.pop(0)[1])
        return self.queue.popleft() if self.queue else None

    # ---- the end

    def export(self, folder: Path) -> Path:
        """Writes what is left behind, laid out like the kit's exported artifacts."""
        shutil.rmtree(folder, ignore_errors=True)
        for path, data in self.files.items():
            if path.startswith("/app/out/"):
                target = folder / "files" / path.lstrip("/")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
        (folder / "evaluator").mkdir(parents=True, exist_ok=True)
        (folder / "evaluator" / "requests.jsonl").write_text("".join(json.dumps(r) + "\n" for r in self.log), encoding="utf-8")
        if self.mcp:
            (folder / "evaluator" / "mcp_log.jsonl").write_text("".join(json.dumps(r) + "\n" for r in self.mcp.log), encoding="utf-8")
        finished = self.final is not None and self.final["type"] == "done"
        if finished:
            (folder / "final_message.md").write_text(self.final.get("final_message", "") + "\n", encoding="utf-8")
        status = "interrupted" if self.cancelled else "completed" if finished else "error"
        run = {"mode": "mock", "status": status, "infrastructure_error": False, "seconds": None, "requests": len(self.log), "usage": None}
        (folder / "run.json").write_text(json.dumps(run, indent=2) + "\n", encoding="utf-8")
        closing = [{"step_id": len(self.steps) + 1, "source": "agent", "message": self.final["final_message"]}] if finished else []
        trajectory = {"schema_version": "ATIF-v1.7", "session_id": "mock", "steps": self.steps + closing, "final_metrics": {}}
        (folder / "trajectory.json").write_text(json.dumps(trajectory, indent=2) + "\n", encoding="utf-8")
        return folder


class Client:
    """What a careful policy uses: matches replies by id and stops asking once time is up."""

    def __init__(self, evaluator: Evaluator):
        self.evaluator, self.count, self.results, self.time_up = evaluator, 0, {}, False

    def ask(self, kind: str, **fields) -> str:
        """Sends a request and returns its id without waiting."""
        self.count += 1
        self.evaluator.send({"type": kind, "id": str(self.count), **fields})
        return str(self.count)

    def wait(self, request_id: str) -> dict:
        while request_id not in self.results:
            message = self.evaluator.receive()
            if message is None:
                raise SuiteError(f"no reply to request {request_id}")
            if message["type"] == "cancel":
                self.time_up = True
            else:
                self.results.setdefault(message["id"], message)
        return self.results[request_id]

    def exec(self, command: str, timeout_sec: int = DEFAULT_TIMEOUT) -> dict:
        return self.wait(self.ask("exec", command=command, timeout_sec=timeout_sec))

    def read(self, path: str) -> bytes:
        return base64.b64decode(self.wait(self.ask("read_file", path=path)).get("content_b64", ""))

    def write(self, path: str, data) -> dict:
        return self.wait(self.ask("write_file", path=path, content_b64=b64(data.encode() if isinstance(data, str) else data)))

    def tool(self, method: str, **params) -> dict:
        """Sends one JSON-RPC message to the task's MCP server and returns its result."""
        body = {"jsonrpc": "2.0", "id": self.count + 1, "method": method, "params": params}
        reply = self.wait(self.ask("http", method="POST", url="http://127.0.0.1:8000/mcp/", headers={"Accept": "application/json, text/event-stream"},
                                   body_b64=b64(json.dumps(body).encode())))
        return json.loads(base64.b64decode(reply["body_b64"]))["result"]

    def done(self, message: str) -> None:
        self.evaluator.send({"type": "done", "final_message": message})


def play(case: Case, policy, folder: Path) -> Path:
    """Runs one scripted policy against the case and exports what it leaves behind."""
    evaluator = Evaluator(case)
    policy(evaluator)
    return evaluator.export(folder)


__all__ = ["Client", "Evaluator", "b64", "play"]
