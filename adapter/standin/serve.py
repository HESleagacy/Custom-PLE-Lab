"""A scripted harness that calls no model, to try the adapter and this machine before spending anything.

It solves the meter case (trn-mcp-01) by using the case's tools, and gives up on every other case. So a rehearsal
on trn-mcp-01 and one other case should show one pass, and one failure with `missing_deliverable`.
"""

import asyncio
import base64
import json
import os

import websockets


async def session(ws) -> None:
    task, count = json.loads(await ws.recv()), 0

    async def call(kind: str, **fields) -> dict:
        nonlocal count
        count += 1
        await ws.send(json.dumps({"type": kind, "id": str(count), **fields}))
        while True:
            message = json.loads(await ws.recv())
            if message["type"] == "cancel":
                raise TimeoutError
            if message.get("id") == str(count):
                return message

    async def tool(name: str, **arguments) -> dict:
        body = {"jsonrpc": "2.0", "id": count + 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}}
        reply = await call("http", method="POST", url=task["mcp_servers"][0]["url"], headers={"Accept": "application/json, text/event-stream"},
                           body_b64=base64.b64encode(json.dumps(body).encode()).decode())
        return json.loads(base64.b64decode(reply["body_b64"]))["result"]["structuredContent"]

    summary = "Time ran out."
    try:
        listing = (await call("exec", command="find /app -type f | sort"))["output"]
        summary = f"I am a scripted stand-in and cannot solve this case. I found:\n{listing}"
        if task["mcp_servers"]:
            raw, scale = (await tool("get_reading", meter="FM-12"))["raw_counts"], await tool("get_calibration", meter="FM-12")
            flow = round((raw - scale["offset"]) / scale["counts_per_l_s"], 2)
            record = (await tool("record_result", meter="FM-12", flow_l_s=flow))["record_id"]
            answer = json.dumps({"meter": "FM-12", "raw_counts": raw, "flow_l_s": flow, "record_id": record})
            await call("write_file", path="/app/out/flow_check.json", content_b64=base64.b64encode(answer.encode()).decode())
            summary = f"Delivered /app/out/flow_check.json: FM-12 reads {flow} L/s, recorded as {record}."
    except TimeoutError:
        pass
    await ws.send(json.dumps({"type": "done", "final_message": summary}))


async def main() -> None:
    async with websockets.serve(session, "0.0.0.0", int(os.environ["PORT"]), max_size=16 * 2**20, ping_interval=None):
        await asyncio.Future()


asyncio.run(main())
