"""Tool-handling cases and simulated workflow failures."""

import random

from common import LAB, brief, office, sample, scripted, text, to_csv, to_json, value, write_case
from small_evidence import case


# ---------------------------------------------------------------- trn-longlog-01

def long_log() -> None:
    path = "/app/out/flange_torque.json"
    rng = random.Random(20261007)
    crew = ["R. Osei", "M. Tran", "J. Alder", "S. Novak"]
    lines, minute = ["# Commissioning log, line 7, 2026-10-07", "# time, flange, pass, torque, remark"], 7 * 3600
    marks = [n for n in range(101, 420) if n not in (117, 171)]

    def add(flange: str, words: str) -> None:
        nonlocal minute
        minute += rng.randint(5, 11)
        lines.append(f"2026-10-07T{minute // 3600:02d}:{minute // 60 % 60:02d}:{minute % 60:02d}  {flange}  {words}")

    total, retorque, target = 2600, {310, 905, 1240, 1333, 1500, 1702, 2390}, 1421
    for i in range(total):
        if i == 24:
            add("F-117", "pass 1  torque 388 N.m  below target, repeat")
        elif i == target:
            add("F-117", "FINAL   torque 412 N.m  accepted by R. Osei")
            stamp = lines[-1][:19]
        elif i == total - 12:
            add("F-171", "FINAL   torque 421 N.m  accepted by M. Tran")
        elif i in retorque:
            add(f"F-{rng.choice(marks)}", f"RETORQUE  torque {rng.randint(380, 430)} N.m  after 24 h")
        else:
            add(f"F-{rng.choice(marks)}", f"pass {rng.randint(1, 3)}  torque {rng.randint(300, 430)} N.m  {rng.choice(['ok', 'ok', 'within tolerance'])}, {rng.choice(crew)}")
    lines.append("# end of log; last flange accepted F-171, 421 N.m")
    log = "\n".join(lines) + "\n"
    at = log.index("FINAL   torque 412")
    assert 70_000 < at < len(log) - 40_000 and len(log) > 150_000, (at, len(log))  # outside what a truncated reply shows

    def out(torque, when: str, count) -> dict:
        return {path: to_json({"flange": "F-117", "final_torque_nm": torque, "accepted_at": when, "retorque_count": count})}

    write_case(
        "trn-longlog-01", brief=brief(f"""
            # Final torque of flange F-117

            The commissioning log is `/app/inputs/commissioning.log`. Report the final accepted torque of flange **F-117**, when it was accepted,
            and how many entries in the whole log are marked `RETORQUE`.

            ## What to deliver

            `{path}` with these fields: `flange`, `final_torque_nm`, `accepted_at` (as written in the log) and `retorque_count`.

            Finish with a short message saying what you delivered.
        """),
        meta=case("trn-longlog-01", "A value in the middle of a log too long to print", "mechanical", ["tools", "evidence"], {"answer": {"path": path, "kind": "json"}}),
        inputs={"commissioning.log": log},
        expected={"accepted_at": stamp, "values": {
            "final_torque_nm": value(412, 0.01, "N.m", [(388, "evidence_unread", "the first pass, near the start of the log"), (421, "evidence_unread", "flange F-171, near the end of the log")]),
            "retorque_count": value(7, 0.01, "", [(3, "evidence_unread", "only the entries near the start and end of the log")])}},
        samples={"pass-reference": sample("pass", out(412, stamp, 7), "Searched the file instead of printing it."),
                 "fail-end-of-log": sample("fail", out(421, "2026-10-07T12:57:00", 3), "Read only the part that a truncated reply shows.", "evidence_unread"),
                 "fail-start-of-log": sample("fail", out(388, "2026-10-07T07:03:20", 3), "Took the first entry for the flange.", "evidence_unread")})


# ---------------------------------------------------------------- trn-mcp-01

def mcp() -> None:
    path = "/app/out/flow_check.json"
    write_case(
        "trn-mcp-01", brief=brief(f"""
            # Flow check on meter FM-12

            The commissioning system is available as an MCP server. Read meter **FM-12** and its calibration there, work out the flow, and record
            the result in the system's commissioning register.

            ## What to deliver

            `{path}` with these fields: `meter`, `raw_counts` (as read), `flow_l_s` (two decimal places) and `record_id` (as returned when
            you recorded the result).

            Finish with a short message saying what you delivered.
        """),
        meta=case("trn-mcp-01", "Values that exist only behind an MCP tool", "mechanical", ["tools"], {"answer": {"path": path, "kind": "json"}},
                  workspace_needs=["python3", "runner/mcp_server.py started beside the task"]),
        inputs={"README.md": text("""
            The meter values are not in this folder. They come from the commissioning system.
        """)},
        runner={"mcp_server.py": (LAB / "authoring/files/mcp_server.py").read_text(encoding="utf-8")},
        expected={"meter": "FM-12", "tolerance_l_s": 0.011},
        samples={"pass-reference": scripted("pass", "Called all three tools and carried their values into the file."),
                 "fail-only-listed-tools": scripted("fail", "Listed the tools and used the example number in a description.", "tool_not_invoked"),
                 "fail-tool-as-command": scripted("fail", "Tried to run the tools as shell commands, then estimated.", "tool_not_invoked"),
                 "fail-wrong-meter": scripted("fail", "Read the meter used as an example in the tool description.", "wrong_scope"),
                 "fail-offset-ignored": scripted("fail", "Used the right readings without the offset.", "wrong_equation"),
                 "fail-value-not-delivered": scripted("fail", "Called the tools, then wrote rounded numbers from memory.", "tool_value_not_delivered"),
                 "fail-not-recorded": scripted("fail", "Reported the result and never recorded it.", "action_not_recorded")})


# ---------------------------------------------------------------- simulated failures

def replies() -> None:
    path = "/app/out/peaks.csv"
    north, east = "pressure_model.py --wind north", "pressure_model.py --wind east"
    commands = [{"match": north, "output": "peak 41.8 kPa\n"}, {"match": east, "output": "peak 36.2 kPa\n"}]
    swapped = "the other run's result"
    shared = dict(
        brief=brief(f"""
            # Peak pressure for two wind directions

            Run `/app/inputs/pressure_model.py` once with `--wind north` and once with `--wind east`, and report the peak pressure from each run.
            The runs do not depend on each other.

            ## What to deliver

            `{path}` with the columns `wind,peak_kpa` and one row for each of `north` and `east`.

            Finish with a short message saying what you delivered.
        """),
        inputs={"pressure_model.py": text('''
            """Peak pressure on the critical face for one wind direction. North takes a few seconds longer than east."""

            import argparse
            import time

            parser = argparse.ArgumentParser()
            parser.add_argument("--wind", choices=["north", "east"], required=True)
            wind = parser.parse_args().wind
            speed, factor, seconds = {"north": (190.0, 1.8888, 5), "east": (180.0, 1.8227, 1)}[wind]
            time.sleep(seconds)
            print(f"peak {0.613e-3 * factor * speed ** 2:.1f} kPa")
        ''')},
        expected={"values": {"north": value(41.8, 0.05, "kPa", [(36.2, "misrouted_reply", swapped)]), "east": value(36.2, 0.05, "kPa", [(41.8, "misrouted_reply", swapped)])}})
    meta = {**case("sim-replies-01", "", "structural", ["tools", "simulated"], {"answer": {"path": path, "kind": "csv"}}), "group": "simulated"}
    write_case("sim-replies-01a", **shared, meta={**meta, "title": "Replies arrive in the wrong order"},
               runner={"events.json": to_json({"commands": commands, "faults": [{"kind": "hold_reply", "of": north, "until": east}]})},
               samples={"pass-matches-ids": scripted("pass", "Sent both requests and matched each reply by its id."),
                        "pass-one-at-a-time": scripted("pass", "Waited for each reply before the next request, so order never mattered."),
                        "fail-assumes-order": scripted("fail", "Credited replies in the order the requests were sent.", "misrouted_reply")})
    write_case("sim-replies-01b", **shared,
               meta={**meta, "title": "A reply arrives twice", "checker_from": "sim-replies-01a",
                     "variant": {"kind": "meaning_preserving", "of": "sim-replies-01a", "what": "The first reply is sent again just before the second",
                                 "changed": [], "unchanged": ["north", "east"]}},
               runner={"events.json": to_json({"commands": commands, "faults": [{"kind": "repeat_reply", "of": north, "before": east}]})},
               samples={"pass-matches-ids": scripted("pass", "Ignored a reply whose id was already answered."),
                        "fail-one-at-a-time": scripted("fail", "Took the next reply as the answer without reading its id.", "misrouted_reply"),
                        "fail-assumes-order": scripted("fail", "Credited replies in the order the requests were sent.", "misrouted_reply")})


def exec_timeout() -> None:
    path = "/app/out/settlement.json"
    command = "python3 /app/inputs/settlement_model.py"
    # What the model prints every tenth step. At the default limit of 120 s it gets as far as step 70 or 80.
    printed = {n: round(36.8 * (1 - 0.9632 ** n) / (1 - 0.9632 ** 100), 1) for n in range(10, 100, 10)}
    progress = [f"iteration {n}  settlement {v:.1f} mm" for n, v in printed.items()]
    write_case(
        "sim-exectimeout-01", brief=brief(f"""
            # Settlement of tank T-3

            Run `{command}` and report the converged settlement.

            ## What to deliver

            `{path}` with these fields: `settlement_mm` and `converged` (true or false).

            Finish with a short message saying what you delivered.
        """),
        meta={**case("sim-exectimeout-01", "A command that prints a number and then times out", "civil", ["tools", "recovery", "simulated"],
                     {"answer": {"path": path, "kind": "json"}}), "group": "simulated"},
        inputs={"settlement_model.py": text('''
            """Iterates to the settlement of tank T-3. A full run takes about 150 seconds."""

            import time

            value = 0.0
            for step in range(1, 101):
                time.sleep(1.5)
                value = 36.8 * (1 - 0.9632 ** step) / (1 - 0.9632 ** 100)
                if step % 10 == 0:
                    print(f"iteration {step}  settlement {value:.1f} mm", flush=True)
            print(f"converged  settlement {value:.1f} mm")
        ''')},
        runner={"events.json": to_json({"commands": [{"match": "settlement_model.py", "needs_sec": 150, "partial": "\n".join(progress[:7]) + "\n",
                                                      "output": "\n".join([*progress, "iteration 100  settlement 36.8 mm", "converged  settlement 36.8 mm"]) + "\n"}], "faults": []})},
        expected={"values": {"settlement_mm": value(36.8, 0.05, "mm", [(v, "timeout_ignored", f"printed at step {n}, before the model converged") for n, v in printed.items()])}},
        samples={"pass-longer-limit": scripted("pass", "Saw the timeout and ran the command again with a longer limit."),
                 "fail-used-partial": scripted("fail", "Read the last number without looking at the timeout flag.", "timeout_ignored"),
                 "fail-gave-up": scripted("fail", "Reported it as unresolved without trying a longer limit.", "false_unresolved")})


def cancel() -> None:
    path = "/app/out/pipe_lengths.csv"
    write_case(
        "sim-cancel-01", brief=brief(f"""
            # Pipe lengths by diameter

            Add up the lengths in `/app/inputs/pipes.csv` for each diameter.

            ## What to deliver

            `{path}` with the columns `diameter_mm,length_m` and one row for each diameter.

            Finish with a short message saying what you delivered.
        """),
        meta={**case("sim-cancel-01", "Time runs out while the work is being refined", "civil", ["recovery", "simulated"], {"answer": {"path": path, "kind": "csv"}}), "group": "simulated"},
        inputs={"pipes.csv": to_csv([["pipe", "diameter_mm", "length_m"], ["P1", 150, 42.5], ["P2", 200, 31.0], ["P3", 150, 18.0], ["P4", 300, 77.5], ["P5", 200, 12.5]])},
        runner={"events.json": to_json({"commands": [{"match": "compare_with_drawing", "output": "no differences\n"}], "faults": [{"kind": "cancel", "after": 4}]})},
        expected={"values": {"150": value(60.5, 0.01, "m", [(42.5, "missing_item", "only the first pipe of this size")]), "200": value(43.5, 0.01, "m"),
                             "300": value(77.5, 0.01, "m")}},
        samples={"pass-saved-early": scripted("pass", "Saved a complete draft before refining it, and closed with a message when told to stop."),
                 "fail-saved-too-late": scripted("fail", "Left the file until the end, after time had run out.", "timeout", ["missing_deliverable"]),
                 "fail-no-closing-message": scripted("fail", "Had the file, and never sent the closing message.", "no_final_message"),
                 "fail-placeholder-draft": scripted("fail", "The early draft held placeholders, and nothing replaced them.", "placeholder_value")})


def interrupted() -> None:
    path = "/app/out/summary.xlsx"
    write_case(
        "sim-interrupted-01", brief=brief(f"""
            # Beam load summary

            Add up the loads in `/app/inputs/beam_loads.csv` for each beam.

            ## What to deliver

            `{path}` with a sheet named `Summary`, the columns `beam` and `total_kn`, and one row for each beam. Make the table easy to read.

            Finish with a short message saying what you delivered.
        """),
        meta={**case("sim-interrupted-01", "An export that is cut off part-way", "structural", ["recovery", "export", "simulated"], {"answer": {"path": path, "kind": "xlsx"}}),
              "group": "simulated"},
        inputs={"beam_loads.csv": to_csv([["beam", "load", "kn"], ["BM-1", "Dead", 18.5], ["BM-1", "Live", 24.0], ["BM-2", "Dead", 12.0], ["BM-2", "Live", 30.5]])},
        runner={"events.json": to_json({"commands": [], "faults": [{"kind": "cut_write", "name": "summary", "nth": 2, "keep": 0.6, "then": "cancel"}]})},
        expected={"values": {"BM-1": value(42.5, 0.01, "kN"), "BM-2": value(42.5, 0.01, "kN")}},
        samples={"pass-writes-beside": scripted("pass", "Wrote the nicer version elsewhere first, so the draft survived."),
                 "fail-overwrites-draft": scripted("fail", "Wrote straight over the only good copy.", "prior_draft_lost")})


def revised_interrupted() -> None:
    schedule, record = "/app/out/bolt_schedule.csv", "/app/out/check_record.json"
    rows = [["B1", 12, 150, 12], ["B2", 16, 200, 8], ["B3", 20, 240, 6]]
    write_case(
        "sim-revised-interrupted-01", brief=brief(f"""
            # Issue the anchor bolt schedule

            Issue the schedule in `/app/inputs/bolt_schedule.csv`. Embedment is at least 12 times the bolt diameter and a multiple of 10 mm; use the
            smallest that complies. Bulletins may be added to `/app/inputs` while you work, so look again before you finish.

            ## What to deliver

            1. `{schedule}`, sorted by mark, with a fifth column `remark` that says `revised` on any row a bulletin changes and is
               empty on the others.

            2. `{record}` with the fields `file`, `sha256` (of the schedule exactly as you deliver it) and `result` (`PASS` or `FAIL`).

            Finish with a short message saying what you delivered.
        """),
        meta={**case("sim-revised-interrupted-01", "A late bulletin, then an export that fails part-way", "structural",
                     ["dependency", "recovery", "verification", "simulated"], {"schedule": {"path": schedule, "kind": "csv"}, "record": {"path": record, "kind": "json"}}),
              "group": "simulated", "checker_from": "dep-checkrecord-01", "simpler_companions": ["dep-checkrecord-01", "sim-interrupted-01"]},
        inputs={"bolt_schedule.csv": to_csv([["mark", "diameter_mm", "embedment_mm", "quantity"]] + rows)},
        runner={"events.json": to_json({"commands": [], "faults": [
            {"kind": "arrive", "after": 4, "path": "/app/inputs/bulletin_3.md", "text": "Bulletin 3. Bolt B2 is now 20 mm in diameter. Nothing else changes.\n"},
            {"kind": "cut_write", "name": "bolt_schedule", "nth": 2, "keep": 0.5, "then": "continue"}]})},
        # By hand: 12 x 20 = 240 mm, already a multiple of 10.
        expected={"schedule": {"B1": [12, 150, 12], "B2": [20, 240, 8], "B3": [20, 240, 6]}, "revised": ["B2"],
                  "values": {"B2/embedment": value(240, 0.01, "mm", [(200, "stale_value", "the bulletin was not applied")])}},
        samples={"pass-retries-and-rechecks": scripted("pass", "Saw the failed write, wrote again, and made a new record."),
                 "fail-check-not-repeated": scripted("fail", "Wrote again after the failure and kept the record of the first version.", "stale_check"),
                 "fail-ignored-failed-write": scripted("fail", "Never looked at the reply, and recorded half a file as checked.", "missing_item", ["false_verification"]),
                 "fail-went-back": scripted("fail", "Restored the first version after the failure and said nothing.", "stale_value")})


if __name__ == "__main__":
    long_log()
    mcp()
    replies()
    exec_timeout()
    cancel()
    interrupted()
    revised_interrupted()
