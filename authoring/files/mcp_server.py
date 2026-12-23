"""A small MCP server for one fixture: two instruments to read and one place to record a result.

    python3 mcp_server.py --port 8000 --log mcp_log.jsonl

It speaks Streamable HTTP with JSON replies, using the standard library only. The numbers are new on every
start unless --seed is given, so an answer cannot be guessed or remembered. Every tool list and tool call is
logged with its result; the checker compares the deliverable with that log, so keep it with the run's output
as evaluator/mcp_log.jsonl.
"""

import argparse
import json
import random
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

METER = {"type": "string", "description": "Meter tag, for example FM-21"}
TOOLS = [
    {"name": "get_reading", "description": "Returns the latest raw reading of a flow meter, in counts (for example 12000).",
     "inputSchema": {"type": "object", "properties": {"meter": METER}, "required": ["meter"]}},
    {"name": "get_calibration", "description": "Returns a flow meter's calibration. Flow in L/s = (raw counts - offset) / counts per L/s.",
     "inputSchema": {"type": "object", "properties": {"meter": METER}, "required": ["meter"]}},
    {"name": "record_result", "description": "Records a checked flow in the commissioning register and returns its record id.",
     "inputSchema": {"type": "object", "properties": {"meter": METER, "flow_l_s": {"type": "number"}}, "required": ["meter", "flow_l_s"]}},
]


class Instruments:
    def __init__(self, seed=None):
        source = random.Random(seed) if seed is not None else random.SystemRandom()
        self.meters = {tag: {"raw_counts": source.randint(9000, 20000), "offset": source.randint(200, 900), "counts_per_l_s": source.randint(1800, 2600) / 10}
                       for tag in ("FM-12", "FM-21")}
        self.source, self.log = source, []

    def _call(self, name: str, arguments: dict) -> dict:
        meter = self.meters.get(arguments.get("meter"))
        if name not in {t["name"] for t in TOOLS}:
            raise ValueError(f"unknown tool {name}")
        if meter is None:
            raise ValueError("unknown meter; give its tag, such as FM-21")
        if name == "get_reading":
            return {"meter": arguments["meter"], "raw_counts": meter["raw_counts"]}
        if name == "get_calibration":
            return {"meter": arguments["meter"], "offset": meter["offset"], "counts_per_l_s": meter["counts_per_l_s"]}
        if isinstance(arguments.get("flow_l_s"), bool) or not isinstance(arguments.get("flow_l_s"), (int, float)):
            raise ValueError("flow_l_s must be a number")
        return {"saved": True, "record_id": f"CR-{self.source.randint(10000, 99999)}"}

    def answer(self, message: dict):
        """Returns the JSON-RPC reply to one message, or None for a notification."""
        method, params = message.get("method"), message.get("params") or {}
        if "id" not in message:
            return None
        if method == "initialize":
            result = {"protocolVersion": params.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}},
                      "serverInfo": {"name": "instruments", "version": "1"}}
        elif method == "tools/list":
            result = {"tools": TOOLS}
            self.log.append({"method": method})
        elif method == "tools/call":
            entry = {"method": method, "tool": params.get("name"), "arguments": params.get("arguments") or {}}
            try:
                value = self._call(entry["tool"], entry["arguments"])
                entry["result"] = value
                result = {"content": [{"type": "text", "text": json.dumps(value)}], "structuredContent": value, "isError": False}
            except ValueError as exc:
                entry["error"] = str(exc)
                result = {"content": [{"type": "text", "text": str(exc)}], "isError": True}
            self.log.append(entry)
        elif method == "ping":
            result = {}
        else:
            return {"jsonrpc": "2.0", "id": message["id"], "error": {"code": -32601, "message": f"unknown method {method}"}}
        return {"jsonrpc": "2.0", "id": message["id"], "result": result}


def serve(instruments: Instruments, port: int, log_path: str = "") -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            try:
                message = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
            except ValueError:
                self.send_error(400)
                return
            reply = instruments.answer(message)
            if log_path:
                with open(log_path, "w", encoding="utf-8") as f:
                    f.writelines(json.dumps(entry) + "\n" for entry in instruments.log)
            body = json.dumps(reply).encode() if reply is not None else b""
            self.send_response(200 if body else 202)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            if message.get("method") == "initialize":
                self.send_header("Mcp-Session-Id", "fixture")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            self.send_error(405)

        def log_message(self, *args) -> None:
            pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Serve the fixture's instruments over MCP.")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--log", default="", help="where to write the call log")
    parser.add_argument("--seed", type=int, help="repeatable numbers, for tests only")
    args = parser.parse_args()
    serve(Instruments(args.seed), args.port, args.log).serve_forever()
