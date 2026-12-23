"""Grades trn-mcp-01 against the MCP server's own call log. See NOTES.md for what each check is for."""

import sys
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "labkit").is_dir())))

from labkit import BLOCKED, main, said, to_number  # noqa: E402


def grade(g) -> None:
    answer, meter, tol = g.load("answer"), g.expected["meter"], g.expected["tolerance_l_s"]
    g.choice("meter", g.field(answer, "meter"), meter, default="wrong_scope")
    if not (g.output / "evaluator" / "mcp_log.jsonl").is_file():  # without the log nothing can be said about the tools
        for cid in ("called:get_reading", "called:get_calibration", "raw_counts", "flow_l_s", "called:record_result", "record_id"):
            g.check(cid, BLOCKED, "tool_not_invoked", detail="no evaluator/mcp_log.jsonl beside the output")
        return
    log = g.evaluator_log("mcp_log")
    calls = [c for c in log if c.get("result")]

    def result(tool: str) -> dict:
        return next((c["result"] for c in reversed(calls) if c["tool"] == tool and c["arguments"].get("meter") == meter), {})

    for tool in ("get_reading", "get_calibration"):
        others = sorted({str(c["arguments"].get("meter")) for c in calls if c["tool"] == tool})
        g.check(f"called:{tool}", bool(result(tool)), "wrong_scope" if others else "tool_not_invoked", expected=meter, observed=others or "never called",
                detail="only another meter was read" if others else f"{sum(c['method'] == 'tools/list' for c in log)} tool lists, no call")
    reading, calibration = result("get_reading"), result("get_calibration")
    stated, flow = g.field(answer, "raw_counts"), g.field(answer, "flow_l_s")
    if reading:
        g.check("raw_counts", BLOCKED if stated is BLOCKED else to_number(stated) == reading["raw_counts"], "tool_value_not_delivered" if stated is not None else "missing_item",
                expected=reading["raw_counts"], observed=stated)
    else:
        g.check("raw_counts", BLOCKED, "tool_value_not_delivered")
    true_flow = None
    if reading and calibration:
        true_flow = (reading["raw_counts"] - calibration["offset"]) / calibration["counts_per_l_s"]
        bare = reading["raw_counts"] / calibration["counts_per_l_s"]
        traps = [{"value": bare, "reason": "wrong_equation", "why": "the offset was left out"}]
        near = to_number(flow)
        if near is not None and abs(near - true_flow) > tol and abs(near - bare) > tol:
            traps = [{"value": near, "reason": "tool_value_not_delivered", "why": "does not follow from the values the tools returned"}]
        g.number("flow_l_s", flow, {"value": round(true_flow, 4), "tol": tol, "unit": "L/s", "traps": traps})
    else:
        g.check("flow_l_s", BLOCKED, "tool_value_not_delivered")
    saved = next((c for c in reversed(calls) if c["tool"] == "record_result" and c["arguments"].get("meter") == meter), None)
    sent = to_number(saved["arguments"].get("flow_l_s")) if saved else None
    g.check("called:record_result", bool(saved) and (true_flow is None or abs(sent - true_flow) <= tol), "wrong_value" if saved else "action_not_recorded",
            expected="recorded with the flow found", observed=sent if saved else "never called")
    number = g.field(answer, "record_id")
    g.check("record_id", BLOCKED if number is BLOCKED or not saved else said(number) == saved["result"]["record_id"], "tool_value_not_delivered" if number else "missing_item",
            expected=saved["result"]["record_id"] if saved else None, observed=number)


def derive(inputs: Path) -> dict:
    """Nothing to work out beforehand: the server makes new numbers on every start."""
    return {}


if __name__ == "__main__":
    main(__file__)
