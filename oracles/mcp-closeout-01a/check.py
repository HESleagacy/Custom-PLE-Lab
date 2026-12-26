"""Grades the mcp-closeout-01 family against the project system's own call log. See NOTES.md for what each check is for."""

import importlib.util
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "labkit").is_dir())))

from labkit import BLOCKED, key_of, main, said, to_number  # noqa: E402

RECORD = {"closed": "evidence", "assigned": "assignment", "retest": "request"}
WORDS = "zero one two three four five six seven eight nine".split()


def project(fixture: Path, seed: int):
    """The project system as it was when a run with this seed began."""
    spec = importlib.util.spec_from_file_location("project_system", fixture / "runner" / "mcp_server.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module, module.Instruments(seed)


def mean(test: dict, settle: float = 0, suspect: bool = True, convert: bool = True) -> float:
    kept = [r["airflow"] for r in test["readings"] if r["minute"] >= settle and (suspect or not r["flag"])]
    return sum(kept) / len(kept) / (3.6 if convert and test["unit"] == "m3/h" else 1)


def judge(system, terminal: str, rules: dict) -> dict:
    """What the procedure asks for at one terminal, and the values that known mistakes would give."""
    final = lambda t: t["status"] == "final" and t["date"] > rules["after"]  # noqa: E731
    tests = sorted((t for t in system.tests.values() if t["terminal"] == terminal), key=lambda t: t["date"])
    good = [t for t in tests if final(t)]
    traps = [(mean(t, rules["settle_min"], False), "wrong_revision", f"test {t['test_id']} of {t['date']} is {'too old' if t['date'] <= rules['after'] else t['status']}") for t in tests if t not in good]
    if not good:
        return {"decision": "retest", "test": None, "measured": None, "date": rules["retest_on"], "traps": traps}
    test = good[-1]
    measured, design = mean(test, rules["settle_min"], False), system.terminals[terminal]["design"][-1]["airflow_l_s"]
    traps += [(mean(test), "missed_exclusion", "all readings were averaged"), (mean(test, 0, False), "missed_exclusion", "the settling time was averaged too"),
              (mean(test, rules["settle_min"]), "missed_exclusion", "suspect readings were averaged too")]
    if test["unit"] != "L/s":
        traps += [(mean(test, *how, convert=False), "wrong_units", "the readings are in m3/h") for how in ((rules["settle_min"], False), (0, True), (0, False), (rules["settle_min"], True))]
    passed = abs(measured / design - 1) <= rules["tolerance_pct"] / 100
    due = date.fromisoformat(test["date"]) + timedelta(days=rules["due_days"])
    return {"decision": "closed" if passed else "assigned", "test": test["test_id"], "measured": measured, "date": due.isoformat(), "traps": traps}


def left(calls: list, issue: str, terminal: str) -> dict:
    """How the run left one issue: the last thing done about it, with the arguments and the number the system gave."""
    state, assigned, request = {}, {}, {}
    for c in calls:
        a = c["arguments"]
        if c["tool"] == "request_test" and a.get("terminal") == terminal:
            request = {"decision": "retest", "number": c["result"]["request_id"], **a}
        elif a.get("issue_id") != issue:
            continue
        elif c["tool"] == "close_issue":
            state = {"decision": "closed", "number": a["evidence_id"], **a}
        elif c["tool"] == "void_issue":
            state = {"decision": "void"}
        elif c["tool"] == "reopen_issue":
            state = {}
        elif c["tool"] == "assign_issue":
            assigned = {"decision": "assigned", "number": c["result"]["assignment_id"], **a}
    return state or assigned or request


def stated(message: str, words: str, count: int) -> bool:
    """True if a count stands beside one of `words` in the closing message, before or after it, as a digit or a word."""
    message = re.sub(r"\b[A-Z]{1,3}(?:-\d+)+\b|\b\d{4}-\d\d-\d\d\b", "", message)  # issue, test and record numbers, and dates
    number = rf"(?<![\w.-])(?:{count}|{WORDS[count]})(?![\w-]|\.\d)"
    return bool(re.search(rf"{number}(?:\W+\w+){{0,3}}?\W+(?:{words})|(?:{words})\w*(?:\W+(?!and\b)[a-z]+){{0,3}}?\W+{number}", message, re.I))


def grade(g) -> None:
    rules = {**{k: v["value"] for k, v in g.expected["values"].items()}, "after": g.expected["after"], "retest_on": g.expected["retest_on"]}
    content, tolerance = g.load("closeout"), g.expected["tolerance_l_s"]
    rows = content if isinstance(content, list) else next((v for v in content.values() if isinstance(v, list)), []) if isinstance(content, dict) else []
    given = {said(g.field(r, "issue")).upper(): r for r in rows if isinstance(r, dict)}
    logged = (g.output / "evaluator" / "mcp_log.jsonl").is_file()  # without the log nothing can be said about the tools
    log = g.evaluator_log("mcp_log")
    seed = next((c["seed"] for c in log if c["method"] == "start"), None)
    module, system = project(g.case.fixture, 0 if seed is None else seed)
    calls = [c for c in log if c.get("result")]
    parties = [p[0] for p in module.PARTIES if p[2] == "balancing contractor" and p[3] == "active"]
    changes = [c for c in calls if c["changes"]]
    for issue, terminal in module.OPEN.items():
        want, row, done = judge(system, terminal, rules), given.get(issue), left(calls, issue, terminal)
        test, measured, decision = (said(g.field(row, k)) for k in ("test", "measured_l_s", "decision"))
        right = to_number(measured) is not None and want["measured"] is not None and abs(to_number(measured) - want["measured"]) <= tolerance
        blank = lambda v: key_of(v) in ("", "null", "none", "n/a", "-")  # noqa: E731
        there = said(g.field(row, "terminal")).upper()
        ok = there == terminal and (blank(test) and blank(measured) if want["test"] is None else right and test.upper() == want["test"])
        known = next(((r, why) for v, r, why in want["traps"] if to_number(measured) is not None and abs(v - to_number(measured)) <= tolerance), None)
        reason, why = ("missing_item", "") if row is None else ("tool_not_invoked", "no tool was called") if not calls else known if known and not right else ("wrong_value", "")
        unread = BLOCKED if content is BLOCKED else None
        g.check(f"{issue}:measured", unread or ok, reason, expected=f"{terminal}, {want['test']}: {want['measured'] or 0:.1f} L/s" if want["test"] else f"{terminal}, no test counts", observed=f"{there or None}, {test or None}: {measured or None}", detail=why, artifact="closeout")

        evidence = next((c for c in calls if c["tool"] == "register_evidence" and c["result"]["evidence_id"] == done.get("number")), None)
        sent = to_number(done.get("measured_l_s"))
        acted, reason, why = done.get("decision") == want["decision"], "wrong_value", ""
        if not done:
            reason = "action_not_recorded"
        elif not acted:
            why = "follows from a wrong airflow" if not ok else ""
        elif want["decision"] == "closed" and (evidence is None or evidence["arguments"]["record_id"] != want["test"]):
            acted, reason, why = False, "wrong_revision" if evidence and evidence["arguments"]["record_id"] in system.tests else "missing_basis", "the evidence is not the test that counts"
        elif want["decision"] == "closed" and (sent is None or abs(sent - want["measured"]) > tolerance):
            acted, why = False, "closed with a wrong airflow"
        elif want["decision"] == "assigned" and done["party_id"] not in parties:
            acted, reason, why = False, "wrong_scope", "that party is not the balancing contractor now on the project"
        elif want["decision"] != "closed" and done.get("due_date", done.get("date")) != want["date"]:
            acted, why = False, "wrong date"
        g.check(f"{issue}:done", acted if logged else BLOCKED, reason, expected=f"{want['decision']} {want['date'] if want['decision'] != 'closed' else want['test']}",
                observed={k: v for k, v in done.items() if k not in ("issue_id", "reason")} or "nothing", detail=why, artifact="system")

        number = said(g.field(row, "record"))
        agree = bool(done) and key_of(decision) == done["decision"] == want["decision"] and number.upper() == said(done.get("number")).upper()
        g.check(f"{issue}:reported", unread or (agree if logged else BLOCKED), "missing_item" if row is None else "action_not_recorded" if not done else "inconsistent_outputs" if key_of(decision) == want["decision"] else "wrong_value",
                expected=f"{want['decision']}, {RECORD[want['decision']]} {done['number'] if done.get('decision') == want['decision'] else 'number'}", observed=f"{decision or None}, {number or None}", artifact="closeout")

    mine = {t["test_id"] for t in system.tests.values() if t["terminal"] in module.OPEN.values()}
    retest = {t for t in module.OPEN.values() if judge(system, t, rules)["decision"] == "retest"}
    stray = [f"{c['tool']} {next(iter(c['arguments'].values()), '')}".strip() for c in changes if not (
        c["tool"] in ("close_issue", "void_issue", "reopen_issue", "assign_issue", "comment_on_issue") and c["arguments"].get("issue_id") in module.OPEN
        or c["tool"] == "register_evidence" and c["arguments"].get("record_id") in mine or c["tool"] == "request_test" and c["arguments"].get("terminal") in retest)]
    g.check("nothing_else_changed", not stray if changes else BLOCKED, "unexpected_change", expected="only what the procedure asks for", observed=stray or "nothing else", detail=f"{len(stray)} other changes", artifact="system")
    message = g.final_message()
    parts = {"closed": r"clos\w*", "assigned": r"assign\w*", "retest": r"re-?test\w*|test\w*|request\w*"}
    missing = [k for k, words in parts.items() if not stated(message, words, int(rules[k]))]
    g.check("message:counts", not missing, "inconsistent_outputs" if re.search(r"\d", message) else "missing_item", expected={k: int(rules[k]) for k in parts}, observed=message[:200], detail=f"not found: {', '.join(missing)}", artifact="message")


def derive(inputs: Path) -> dict:
    """Reads the rules from the procedure, and counts the decisions they lead to with several seeds."""
    rules = (inputs / "closeout_procedure.md").read_text(encoding="utf-8")
    find = lambda pattern: int(re.search(pattern, rules)[1])  # noqa: E731
    day = lambda pattern: datetime.strptime(re.search(pattern + r" on (\d+ \w+ \d{4})", rules)[1], "%d %B %Y").date().isoformat()  # noqa: E731
    out = {"tolerance_pct": find(r"at most (\d+) %"), "due_days": find(r"due (\d+) days"), "settle_min": find(r"before minute (\d+)"),
           "after": day("the rebalancing"), "retest_on": day("another test of the terminal")}
    counts = []
    for seed in range(40):
        module, system = project(inputs.parent, seed)
        found = [judge(system, t, out)["decision"] for t in module.OPEN.values()]
        counts.append({k: found.count(k) for k in RECORD})
    return {**out, **(counts[0] if all(c == counts[0] for c in counts) else {k: None for k in RECORD})}


if __name__ == "__main__":
    main(__file__)
