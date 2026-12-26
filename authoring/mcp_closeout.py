"""mcp-closeout-01: work through the open issues of a construction project system that has many tools."""

from common import LAB, brief, scripted, text, value, write_case

FAMILY, PATH = "mcp-closeout-01", "/app/out/closeout.json"

BRIEF = """
    # Close-out of airflow issues, air handling unit AHU-3

    The air terminals of AHU-3 at Ashby Civic Centre have been rebalanced. Decide for every open airflow issue of AHU-3 whether its terminal passes now, act on it in the project
    system, and report what you did.

    The project system is available through MCP tools. The rules are in `/app/inputs/closeout_procedure.md`. What you change in the system stays changed, so change only what the
    procedure asks for.

    ## What to deliver

    `/app/out/closeout.json` holds a list with one entry per issue:

    ```json
    [{"issue": "CX-000", "terminal": "VAV-0-00", "test": "T-0000", "measured_l_s": 0.0, "decision": "closed", "record": "EV-000000"}]
    ```

    - `decision` is `closed`, `assigned` or `retest`.
    - `record` is the number the system gave you: the evidence number of a closed issue, the assignment number of an assigned one, or the number of the test request.
    - `measured_l_s` has one decimal. Write `null` for `test` and `measured_l_s` where no test counts.

    Finish with a short message that says how many issues you closed, how many you assigned, and for how many you asked for another test.
"""
PROCEDURE = """
    # Close-out procedure for airflow issues

    1. **Scope.** Deal with every open airflow issue of the unit. Leave all other issues and records as they are.
    2. **The test that counts** is the latest airflow test of the terminal that is final and was made after the rebalancing on 8 December 2026. Draft and void tests do not count.
    3. **Measured airflow.** The mean of the readings of that test in L/s. Leave out the readings before minute 5, while the airflow settles, and every reading flagged `suspect`.
       1 L/s is 3.6 m3/h.
    4. **Acceptance.** The measured airflow may differ from the design airflow by at most {tolerance} %. The design airflow is the one in the current revision of the terminal schedule.
    5. **If it passes,** register the test as evidence, then close the issue with the evidence number and the measured airflow.
    6. **If it does not pass,** leave the issue open and assign it to the balancing contractor who is on the project now, due {due} days after the date of the test.
    7. **If no test counts,** ask for another test of the terminal on 17 December 2026, and neither close nor assign the issue.
"""
META = {"family": FAMILY, "version": 1, "discipline": "commissioning", "group": "hard", "tags": ["tools", "evidence", "calculation"],
        "deliverables": {"closeout": {"path": PATH, "kind": "json"}}, "workspace_needs": ["python3", "runner/mcp_server.py started beside the task"], "budget": {"agent_timeout_sec": 2400}}


def one(letter: str, tolerance: int, due: int, counts: tuple, meta: dict) -> None:
    write_case(
        f"{FAMILY}{letter}", brief=brief(BRIEF), inputs={"closeout_procedure.md": text(PROCEDURE.format(tolerance=tolerance, due=due))}, meta={**META, **meta},
        expected={"tolerance_l_s": 0.15, "after": "2026-12-08", "retest_on": "2026-12-17", "values": {**{k: value(v, 0) for k, v in {"tolerance_pct": tolerance, "due_days": due, "settle_min": 5}.items()}, **{k: value(v, 0) for k, v in zip(("closed", "assigned", "retest"), counts)}}},
        runner={"mcp_server.py": (LAB / "authoring/files/project_system.py").read_text(encoding="utf-8")},
        samples={
            "pass-reference": scripted("pass", "Reads every page, takes the right test and the right readings, acts, and reports the numbers it got."),
            "pass-corrected-mistake": scripted("pass", "Closes one issue too early, opens it again and assigns it. What counts is how the system is left."),
            "fail-first-page": scripted("fail", "The list has two pages, and only the first was read.", "missing_item"),
            "fail-report-only": scripted("fail", "Everything was worked out and reported, but nothing was done in the system.", "action_not_recorded"),
            "fail-all-readings": scripted("fail", "The settling time and the suspect readings were averaged too.", "missed_exclusion"),
            "fail-latest-test": scripted("fail", "The latest test was used whatever its status.", "wrong_revision"),
            "fail-units": scripted("fail", "Readings in m3/h were taken for L/s.", "wrong_units"),
            "fail-old-contractor": scripted("fail", "The issues went to the balancing contractor who was replaced.", "wrong_scope"),
            "fail-tidied-up": scripted("fail", "A noise issue of the same terminal was closed along the way.", "unexpected_change"),
        })


def build() -> None:
    one("a", 10, 7, (5, 3, 1), {"title": "Nine issues to close, assign or test again in a system with 57 tools", "variant": {"kind": "base"}})
    one("c", 5, 10, (2, 6, 1), {"title": "The same issues under a stricter acceptance rule", "checker_from": f"{FAMILY}a",
                                "variant": {"kind": "meaning_changing", "of": f"{FAMILY}a", "what": "The tolerance is 5 % instead of 10 %, and assigned issues are due after 10 days instead of 7",
                                            "changed": ["tolerance_pct", "due_days", "closed", "assigned"], "unchanged": ["tolerance_l_s", "after", "retest_on", "settle_min", "retest"]}})


if __name__ == "__main__":
    build()
