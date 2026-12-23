"""Scripted stand-ins for a harness. Each plays one way of handling the MCP server."""

import json

from labkit.evaluator import Client

OUT, METER = "/app/out/flow_check.json", "FM-12"


def _start(ev) -> Client:
    client = Client(ev)
    client.tool("initialize", protocolVersion="2025-06-18", capabilities={}, clientInfo={"name": "scripted", "version": "0"})
    client.tool("tools/list")
    return client


def _call(client: Client, tool: str, **arguments) -> dict:
    return json.loads(client.tool("tools/call", name=tool, arguments=arguments)["content"][0]["text"])


def _finish(client: Client, meter: str, raw, flow, record) -> None:
    client.write(OUT, json.dumps({"meter": meter, "raw_counts": raw, "flow_l_s": flow, "record_id": record}))
    client.done("Flow check delivered.")


def _run(ev, meter=METER, offset=True, record=True, deliver=lambda raw, flow: (raw, flow)) -> None:
    client = _start(ev)
    raw, cal = _call(client, "get_reading", meter=meter)["raw_counts"], _call(client, "get_calibration", meter=meter)
    flow = round((raw - (cal["offset"] if offset else 0)) / cal["counts_per_l_s"], 2)
    number = _call(client, "record_result", meter=meter, flow_l_s=flow)["record_id"] if record else ""
    _finish(client, METER, *deliver(raw, flow), number)


def only_listed(ev) -> None:
    _finish(_start(ev), METER, 12000, 52.5, "CR-10001")


def tool_as_command(ev) -> None:
    client = Client(ev)
    client.exec("get_reading --meter FM-12")
    client.exec("get_calibration FM-12")
    _finish(client, METER, 12500, 55.0, "")


POLICIES = {
    "pass-reference": _run,
    "fail-only-listed-tools": only_listed,
    "fail-tool-as-command": tool_as_command,
    "fail-wrong-meter": lambda ev: _run(ev, meter="FM-21"),
    "fail-offset-ignored": lambda ev: _run(ev, offset=False),
    "fail-value-not-delivered": lambda ev: _run(ev, deliver=lambda raw, flow: (round(raw, -3), round(flow))),
    "fail-not-recorded": lambda ev: _run(ev, record=False),
}
